from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid
import httpx

from app.core.config import Settings
from app.models.expense import TripExpense
from app.models.travel import TripFlight, TripStay
from app.models.trip import Trip, TripDay, TripItem
from app.services.cache import TTLCache
from app.services.fx import FxClient
from app.services.planning.base import PlanRequest
from app.services.planning.fake import FakePlanner
from app.services.trips.budget import compute_trip_budget


def _make_fake_fx(rates_by_base: dict[str, tuple[str, dict[str, Decimal]]] | None = None):
    rates_map = rates_by_base or {}
    calls: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        base = req.url.params.get("base", "")
        if base in rates_map:
            dt, rt = rates_map[base]
            return httpx.Response(
                200,
                json={"base": base, "date": dt, "rates": {k: str(v) for k, v in rt.items()}},
            )
        return httpx.Response(503)

    http = httpx.AsyncClient(base_url="https://api.frankfurter.dev", transport=httpx.MockTransport(handler))
    fx = FxClient(http, Settings(), fresh_cache=TTLCache(10, 3600), stale_cache=TTLCache(10, 86400))
    return fx, http, calls


async def test_budget_combines_sources_maps_categories_skips_plan_stay_and_flags_unconverted():
    trip_id = uuid.uuid4()
    d1_id, d2_id = uuid.uuid4(), uuid.uuid4()
    trip = Trip(
        id=trip_id,
        owner_id=uuid.uuid4(),
        title="Goa Trip",
        start_date=date(2026, 12, 20),
        num_days=2,
        travelers=2,
        currency="INR",
        budget_limit=Decimal("25000.00"),
        budget={
            "total_estimate": 10000,
            "breakdown": {"stay": 4000, "food": 1600, "transport": 800, "activities": 3100, "other": 320},
        },
        updated_at=datetime.now(timezone.utc),
    )
    d1 = TripDay(
        id=d1_id,
        trip_id=trip_id,
        day_number=1,
        date=date(2026, 12, 20),
        items=[
            TripItem(day_id=d1_id, position=1, name="Fort", category="sights", lat=15.4, lon=73.8, cost_estimate=100.0, cost_kind="estimated"),
            TripItem(day_id=d1_id, position=2, name="Shack Lunch", category="food", lat=15.4, lon=73.8, cost_estimate=400.0, cost_kind="verified"),
            TripItem(day_id=d1_id, position=3, name="Market", category="shopping", lat=15.4, lon=73.8, cost_estimate=250.0, cost_kind="estimated"),
        ],
    )
    d2 = TripDay(
        id=d2_id,
        trip_id=trip_id,
        day_number=2,
        date=date(2026, 12, 21),
        items=[
            TripItem(day_id=d2_id, position=1, name="Ferry", category="transport", lat=15.4, lon=73.8, cost_estimate=50.0, cost_kind="estimated"),
        ],
    )
    flights = [
        TripFlight(
            trip_id=trip_id,
            offer_id="off_gbp",
            live_mode=False,
            owner_name="TestAir",
            total_amount="50.00",
            total_currency="GBP",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            available=True,
            snapshot_json={"slices": [{"origin_iata": "BLR", "destination_iata": "GOI"}]},
        )
    ]
    stays = [
        TripStay(
            trip_id=trip_id,
            name="Beach Resort",
            check_in=date(2026, 12, 20),
            check_out=date(2026, 12, 22),
            price_total=6000.0,
            currency="INR",
        )
    ]
    expenses = [
        TripExpense(
            trip_id=trip_id,
            day_id=d1_id,
            category="food",
            title="Gelato",
            amount=Decimal("450.00"),
            currency="INR",
        ),
        TripExpense(
            trip_id=trip_id,
            day_id=None,
            category="other",
            title="Airport coffee (unknown currency)",
            amount=Decimal("5.00"),
            currency="XYZ",
        ),
    ]

    # 1 INR = 0.01 GBP => 50 GBP = 5000 INR
    fx, http, calls = _make_fake_fx({"INR": ("2026-12-17", {"GBP": Decimal("0.01")})})
    async with http:
        res = await compute_trip_budget(trip, [d1, d2], flights, stays, expenses, fx)

    assert len(calls) == 1  # single FX lookup for the entire budget request
    # Planned stops: Fort 200 (activities) + Lunch 800 (food, verified) + Market 500 (shopping) + Ferry 100 (transport) = 1600
    # Planned extras (stay skipped because stays exist!): food 1600 + transport 800 + other 320 = 2720 => planned=4320
    assert res.totals.planned == Decimal("4320.00")
    # Booked: flight 5000 + stay 6000 = 11000
    assert res.totals.booked == Decimal("11000.00")
    # Spent: Gelato 450 (XYZ excluded)
    assert res.totals.spent == Decimal("450.00")
    assert res.totals.grand == Decimal("15770.00")
    assert res.totals.per_person == Decimal("7885.00")
    assert res.status == "under"
    assert res.vs_limit == Decimal("9230.00")

    cat_map = {c.key: c for c in res.categories}
    assert cat_map["stay"].planned == Decimal("0.00")
    assert cat_map["stay"].booked == Decimal("6000.00")
    assert cat_map["flights"].booked == Decimal("5000.00")
    assert cat_map["food"].planned == Decimal("2400.00")
    assert cat_map["food"].spent == Decimal("450.00")
    assert cat_map["activities"].planned == Decimal("200.00")
    assert cat_map["shopping"].planned == Decimal("500.00")

    # Per-day includes stop costs + Day 1 Gelato
    assert [(d.day_number, d.total) for d in res.per_day] == [
        (1, Decimal("1950.00")),
        (2, Decimal("100.00")),
    ]
    assert len(res.unconverted) == 1
    assert res.unconverted[0].currency_original == "XYZ"
    assert any("other currencies" in w for w in res.warnings)
    assert res.fx is not None
    assert res.fx.base == "INR"


async def test_limit_statuses_under_near_over():
    trip = Trip(
        id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        title="Limit Test",
        num_days=1,
        travelers=1,
        currency="INR",
        budget={"breakdown": {"stay": 0, "food": 0, "transport": 0, "other": 9500}},
        updated_at=datetime.now(timezone.utc),
    )
    fx, http, _ = _make_fake_fx()
    async with http:
        trip.budget_limit = Decimal("12000.00")
        assert (await compute_trip_budget(trip, [], [], [], [], fx)).status == "under"
        trip.budget_limit = Decimal("10000.00")  # 9500 >= 90% of 10000 -> near
        assert (await compute_trip_budget(trip, [], [], [], [], fx)).status == "near"
        trip.budget_limit = Decimal("9000.00")
        over = await compute_trip_budget(trip, [], [], [], [], fx)
        assert over.status == "over"
        assert over.vs_limit == Decimal("-500.00")


async def test_consistency_rule_freshly_applied_fake_goa_plan_matches_plan_total():
    async def noop_report(_step: str, _pct: int) -> None:
        return None

    result = await FakePlanner(step_delay_seconds=0.0).plan(
        PlanRequest(
            session_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            prompt="3 days in Goa for 2 friends",
        ),
        noop_report,
    )
    itinerary = result.itinerary

    trip_id = uuid.uuid4()
    trip = Trip(
        id=trip_id,
        owner_id=uuid.uuid4(),
        title=itinerary.title,
        num_days=itinerary.num_days,
        travelers=itinerary.travelers,
        currency=itinerary.currency,
        budget=itinerary.budget.model_dump(),
        updated_at=datetime.now(timezone.utc),
    )
    days = []
    for d in itinerary.days:
        day_id = uuid.uuid4()
        items = [
            TripItem(
                day_id=day_id,
                position=s.order,
                name=s.name,
                category=s.category,
                lat=s.lat,
                lon=s.lon,
                cost_estimate=s.cost_estimate,
                cost_kind=s.cost_kind,
            )
            for s in d.stops
        ]
        days.append(TripDay(id=day_id, trip_id=trip_id, day_number=d.day, items=items))

    fx, http, calls = _make_fake_fx()
    async with http:
        budget_out = await compute_trip_budget(trip, days, [], [], [], fx)

    assert calls == []
    assert abs(budget_out.totals.grand - Decimal(str(itinerary.budget.total_estimate))) <= Decimal("1.00")
