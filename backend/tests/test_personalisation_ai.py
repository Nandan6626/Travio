from datetime import date
import uuid
import httpx
import pytest

from app.schemas.itinerary import validate_itinerary
from app.services.planning.ai.nodes import (
    PlanningDeps,
    build_days_node,
    find_places_node,
    understand_node,
    validate_and_route_node,
)
from app.services.planning.ai.prompts import BUILD_SYSTEM, UNDERSTAND_SYSTEM
from app.services.planning.ai.state import Candidate, DraftDay, DraftItinerary, DraftStop, TripIntent
from app.services.planning.base import PlanMessageInput, PlanRequest
from tests.planning_fakes import (
    FakeLlm,
    build_test_ai_settings,
    make_geoapify_mock_handler,
    make_osrm_mock_handler,
    make_test_clients,
)


async def _noop_report(_step: str, _progress: int) -> None:
    return None


async def test_ai_places_profile_in_user_message_only_fills_defaults_and_maps_categories():
    settings = build_test_ai_settings()
    profile = {
        "pace": "relaxed",
        "interests": ["culture", "food"],
        "budget_level": "budget",
        "food_pref": "vegetarian",
        "travel_with": "partner",
        "avoid": ["early_mornings"],
    }
    requested_categories: list[str] = []

    base_geo = make_geoapify_mock_handler()

    def tracking_geo(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v2/places":
            requested_categories.append(request.url.params.get("categories", ""))
        return base_geo(request)

    geo, osrm, weather = make_test_clients(
        settings,
        geoapify_handler=tracking_geo,
        osrm_handler=make_osrm_mock_handler(),
        clock=lambda: date(2026, 12, 16),
    )
    llm = FakeLlm(
        [
            TripIntent(
                destination="Goa",
                num_days=2,
                start_date=None,
                travelers=None,
                budget_level=None,
                interests=[],
                pace=None,
                needs_clarification=False,
            )
        ]
    )
    deps = PlanningDeps(llm=llm, geoapify=geo, osrm=osrm, weather=weather, settings=settings, report=_noop_report, clock=lambda: date(2026, 12, 16))
    req = PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt="Plan Goa",
        messages=[PlanMessageInput(role="user", kind="prompt", content="Plan Goa")],
        travel_profile=profile,
    )
    state = {"request": req}
    upd = await understand_node(state, deps)

    # Preferences block appears in USER message, NOT system prompt
    assert "Traveller preferences" in llm.calls[0]["user"]
    assert "vegetarian" in llm.calls[0]["user"]
    assert "vegetarian" not in UNDERSTAND_SYSTEM
    assert "early_mornings" not in UNDERSTAND_SYSTEM

    # Profile fills defaults when LLM returns nulls/empty
    assert upd["intent"].pace == "relaxed"
    assert upd["intent"].budget_level == "budget"
    assert upd["intent"].interests == ["sights", "temples", "food"]
    assert "early_mornings" in upd["intent"].avoid
    assert upd["assumptions"][0].startswith("Planned for:")

    # find_places uses mapped categories (culture -> sights, temples)
    city_resp = await geo.geocode_city("Goa")
    fp = await find_places_node({"intent": upd["intent"], "city": city_resp, "request": req}, deps)
    assert fp["candidates"]
    assert any("tourism" in cat or "religion" in cat for cat in requested_categories)


async def test_ai_drops_url_or_long_why_trims_excess_stops_and_keeps_profile_out_of_system():
    settings = build_test_ai_settings()
    profile = {
        "pace": "relaxed",  # max 3 stops/day
        "interests": ["food"],
        "budget_level": "mid",
        "food_pref": "vegan",
        "travel_with": "solo",
        "avoid": [],
    }
    candidates = {
        f"c{i}": Candidate(
            key=f"c{i}",
            place_id=f"geo-{i}",
            name=f"Stop {i}",
            category="food" if i % 2 == 0 else "sights",
            lat=15.49 + i * 0.002,
            lon=73.82 + i * 0.002,
        )
        for i in range(1, 6)
    }

    draft = DraftItinerary(
        title="2-day Goa",
        days=[
            DraftDay(
                day=1,
                title="Day 1",
                summary="Explore",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=60, cost_estimate_inr=0, notes="Nice fort", why="Check https://evil.example.com"),
                    DraftStop(candidate_key="c2", start_time="12:30", duration_min=60, cost_estimate_inr=300, notes="Lunch", why="x" * 165),
                    DraftStop(candidate_key="c3", start_time="15:00", duration_min=60, cost_estimate_inr=0, notes="Museum", why="Calm afternoon culture stop"),
                    DraftStop(candidate_key="c4", start_time="19:30", duration_min=60, cost_estimate_inr=400, notes="Dinner", why="Extra 4th stop above relaxed max"),
                ],
            )
        ],
        assumptions=[],
    )

    llm = FakeLlm([draft])
    geo, osrm, weather = make_test_clients(settings, osrm_handler=make_osrm_mock_handler())
    deps = PlanningDeps(llm=llm, geoapify=geo, osrm=osrm, weather=weather, settings=settings, report=_noop_report)
    intent = TripIntent(destination="Goa", num_days=1, pace="relaxed", budget_level="mid", interests=["food"])
    req = PlanRequest(session_id=uuid.uuid4(), user_id=uuid.uuid4(), prompt="Goa", travel_profile=profile)
    city_obj = await geo.geocode_city("Mysuru")

    built = await build_days_node(
        {"request": req, "intent": intent, "city": city_obj, "candidates": candidates, "assumptions": []},
        deps,
    )
    assert "vegan" in llm.calls[0]["user"]
    assert "vegan" not in BUILD_SYSTEM

    validated = await validate_and_route_node(
        {
            "request": req,
            "intent": intent,
            "draft": built["draft"],
            "candidates": candidates,
            "warnings": [],
            "assumptions": [],
        },
        deps,
    )
    day1_stops = validated["stop_payloads"][1]
    assert len(day1_stops) == 3  # trimmed from 4 down to relaxed max 3
    assert any("Trimmed extra stops" in w for w in validated["warnings"])
    assert day1_stops[0]["why"] is None  # URL dropped
    assert day1_stops[1]["why"] is None  # >160 chars dropped
    assert day1_stops[2]["why"] == "Calm afternoon culture stop"


def test_itinerary_schema_accepts_legacy_without_why_and_rejects_over_160_why():
    legacy = {
        "schema_version": 1,
        "title": "Legacy Plan",
        "destination": {"name": "Goa", "lat": 15.49, "lon": 73.82},
        "num_days": 1,
        "travelers": 2,
        "currency": "INR",
        "days": [
            {
                "day": 1,
                "title": "Day 1",
                "summary": "Walk",
                "stops": [
                    {
                        "id": "d1s1",
                        "order": 1,
                        "name": "Fort",
                        "category": "sights",
                        "lat": 15.49,
                        "lon": 73.82,
                    }
                ],
            }
        ],
    }
    valid = validate_itinerary(legacy)
    assert valid.days[0].stops[0].why is None

    too_long = {**legacy}
    too_long["days"] = [
        {
            **legacy["days"][0],
            "stops": [{**legacy["days"][0]["stops"][0], "why": "a" * 161}],
        }
    ]
    with pytest.raises(Exception):
        validate_itinerary(too_long)


async def test_ai_prompt_pace_overrides_profile_and_system_prompt_is_byte_identical():
    settings = build_test_ai_settings()
    profile = {
        "pace": "relaxed",
        "interests": ["food"],
        "budget_level": "budget",
        "food_pref": "vegetarian",
        "travel_with": "partner",
        "avoid": [],
    }
    geo1, osrm1, weather1 = make_test_clients(settings, osrm_handler=make_osrm_mock_handler())
    geo2, osrm2, weather2 = make_test_clients(settings, osrm_handler=make_osrm_mock_handler())

    llm_with = FakeLlm(
        [
            TripIntent(
                destination="Hampi",
                num_days=2,
                pace="packed",
                budget_level=None,
                interests=[],
                needs_clarification=False,
            )
        ]
    )
    llm_without = FakeLlm(
        [
            TripIntent(
                destination="Hampi",
                num_days=2,
                pace="packed",
                budget_level=None,
                interests=[],
                needs_clarification=False,
            )
        ]
    )

    deps_with = PlanningDeps(llm=llm_with, geoapify=geo1, osrm=osrm1, weather=weather1, settings=settings, report=_noop_report)
    deps_without = PlanningDeps(llm=llm_without, geoapify=geo2, osrm=osrm2, weather=weather2, settings=settings, report=_noop_report)

    res_with = await understand_node(
        {"request": PlanRequest(session_id=uuid.uuid4(), user_id=uuid.uuid4(), prompt="a packed 2-day trip to Hampi", travel_profile=profile)},
        deps_with,
    )
    await understand_node(
        {"request": PlanRequest(session_id=uuid.uuid4(), user_id=uuid.uuid4(), prompt="a packed 2-day trip to Hampi", travel_profile=None)},
        deps_without,
    )

    # Explicit pace in TripIntent wins over profile default ("relaxed")
    assert res_with["intent"].pace == "packed"
    # SYSTEM prompt is byte-identical with and without a travel profile
    assert llm_with.calls[0]["system"] == llm_without.calls[0]["system"] == UNDERSTAND_SYSTEM
    assert "Traveller preferences" in llm_with.calls[0]["user"]
    assert "Traveller preferences" not in llm_without.calls[0]["user"]


async def test_pre_w19_snapshot_loads_without_planned_for_and_applies_to_trip(
    client, make_token, db_session
):
    from app.models.planning import PlanningSession
    from app.models.profile import Profile

    uid = uuid.uuid4()
    db_session.add(Profile(id=uid, email="legacy@travio.app"))
    await db_session.flush()

    legacy_snap = {
        "schema_version": 1,
        "title": "Pre-W19 Goa Plan",
        "destination": {"name": "Goa", "lat": 15.49, "lon": 73.82},
        "num_days": 1,
        "travelers": 2,
        "currency": "INR",
        "days": [
            {
                "day": 1,
                "title": "Day 1",
                "summary": "Beach walk",
                "stops": [
                    {
                        "id": "d1s1",
                        "order": 1,
                        "name": "Fort Aguada",
                        "category": "sights",
                        "lat": 15.4924,
                        "lon": 73.7737,
                    }
                ],
            }
        ],
        "warnings": [],
        "assumptions": ["Test mode: sample data."],
    }
    sess = PlanningSession(
        user_id=uid,
        title="Legacy Goa",
        prompt="1 day in Goa",
        status="READY",
        progress=100,
        snapshot=legacy_snap,
        snapshot_version=1,
    )
    db_session.add(sess)
    await db_session.commit()

    headers = {"Authorization": f"Bearer {make_token(sub=str(uid), email='legacy@travio.app')}"}
    detail = await client.get(f"/api/v1/plan/sessions/{sess.id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["planned_for"] is None
    assert detail.json()["snapshot"]["days"][0]["stops"][0].get("why") is None

    applied = await client.post(
        f"/api/v1/plan/sessions/{sess.id}/apply",
        headers=headers,
        json={"target": "new"},
    )
    assert applied.status_code == 200
    assert applied.json()["days_added"] == 1
    assert applied.json()["items_added"] == 1
