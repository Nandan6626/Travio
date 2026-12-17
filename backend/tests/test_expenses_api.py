from datetime import date, datetime, timezone
from decimal import Decimal
import uuid
import httpx
import pytest

from app.api.deps import get_fx_client
from app.core.config import Settings
from app.main import app
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.services.cache import TTLCache
from app.services.fx import FxClient


async def _seed_trip(db_session):
    owner_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    other_owner = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="exp-owner@travio.app", display_name="Nandan"),
            Profile(id=viewer_id, email="exp-viewer@travio.app", display_name="Asha"),
            Profile(id=stranger_id, email="exp-stranger@travio.app"),
            Profile(id=other_owner, email="exp-other@travio.app"),
        ]
    )
    await db_session.flush()

    trip = Trip(
        owner_id=owner_id,
        title="Goa Budget Trip",
        destination_name="Goa",
        start_date=date(2026, 12, 20),
        num_days=2,
        travelers=2,
        currency="INR",
        budget={
            "total_estimate": 8000,
            "breakdown": {"stay": 3500, "food": 2000, "transport": 1000, "activities": 1100, "other": 400},
        },
    )
    other_trip = Trip(owner_id=other_owner, title="Other", num_days=1, travelers=1)
    db_session.add_all([trip, other_trip])
    await db_session.flush()
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
            TripMember(trip_id=other_trip.id, user_id=other_owner, role="OWNER"),
        ]
    )
    d1 = TripDay(trip_id=trip.id, day_number=1, date=date(2026, 12, 20), title="Day 1")
    other_day = TripDay(trip_id=other_trip.id, day_number=1, title="Other D1")
    db_session.add_all([d1, other_day])
    await db_session.flush()
    db_session.add(
        TripItem(
            day_id=d1.id,
            position=1,
            name="Fort",
            category="sights",
            lat=15.4,
            lon=73.8,
            cost_estimate=550.0,
            cost_kind="estimated",
        )
    )
    await db_session.commit()
    return trip.id, d1.id, other_day.id, owner_id, viewer_id, stranger_id


@pytest.fixture
def mock_fx():
    http = httpx.AsyncClient(
        base_url="https://api.frankfurter.dev",
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(200, json={"base": "INR", "date": "2026-12-17", "rates": {"USD": 0.012}})
        ),
    )
    fx = FxClient(http, Settings(), fresh_cache=TTLCache(10, 3600), stale_cache=TTLCache(10, 86400))
    app.dependency_overrides[get_fx_client] = lambda: fx
    yield fx
    app.dependency_overrides.pop(get_fx_client, None)


async def test_expenses_crud_validation_limit_stale_and_budget_read(
    client, make_token, db_session, mock_fx
):
    trip_id, day1_id, foreign_day_id, owner_id, viewer_id, stranger_id = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='exp-owner@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='exp-viewer@travio.app')}"}

    # Validation checks: amount 0 -> 422, lowercase currency -> 422, foreign day -> 404, non-member payer -> 422
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/expenses",
            headers=owner_h,
            json={"title": "Zero", "category": "food", "amount": 0, "currency": "INR"},
        )
    ).status_code == 422
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/expenses",
            headers=owner_h,
            json={"title": "Lower", "category": "food", "amount": 100, "currency": "inr"},
        )
    ).status_code == 422
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/expenses",
            headers=owner_h,
            json={"title": "Bad Day", "category": "food", "amount": 100, "currency": "INR", "day_id": str(foreign_day_id)},
        )
    ).status_code == 404
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/expenses",
            headers=owner_h,
            json={"title": "Bad Payer", "category": "food", "amount": 100, "currency": "INR", "paid_by": str(stranger_id)},
        )
    ).status_code == 422

    # Create valid expense -> appears in list and GET budget
    t0 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    created = await client.post(
        f"/api/v1/trips/{trip_id}/expenses",
        headers=owner_h,
        json={
            "title": "Seafood Lunch",
            "category": "food",
            "amount": 950.50,
            "currency": "INR",
            "spent_on": "2026-12-20",
            "day_id": str(day1_id),
            "paid_by": str(viewer_id),
            "notes": "Near beach",
        },
    )
    assert created.status_code == 201
    exp = created.json()
    assert exp["amount"] == 950.5
    assert exp["paid_by_name"] == "Asha"
    exp_id = exp["id"]

    t1 = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    assert t1 != t0

    # Set budget limit with stale check
    limit_ok = await client.patch(
        f"/api/v1/trips/{trip_id}/budget-limit",
        headers=owner_h,
        json={"budget_limit": 20000, "base_updated_at": t1},
    )
    assert limit_ok.status_code == 200
    assert limit_ok.json()["budget_limit"] == 20000.0

    # Reusing t1 -> 409 stale
    limit_stale = await client.patch(
        f"/api/v1/trips/{trip_id}/budget-limit",
        headers=owner_h,
        json={"budget_limit": 15000, "base_updated_at": t1},
    )
    assert limit_stale.status_code == 409
    assert limit_stale.json()["code"] == "stale"

    # Viewer can read budget & see new expense reflected
    b_resp = await client.get(f"/api/v1/trips/{trip_id}/budget", headers=viewer_h)
    assert b_resp.status_code == 200
    b = b_resp.json()
    assert b["totals"]["planned"] == 8000.0
    assert b["totals"]["spent"] == 950.5
    assert b["totals"]["grand"] == 8950.5
    assert b["status"] == "under"

    # Patch and delete expense
    upd = await client.patch(
        f"/api/v1/trips/{trip_id}/expenses/{exp_id}",
        headers=owner_h,
        json={"amount": 1000},
    )
    assert upd.status_code == 200
    assert upd.json()["amount"] == 1000.0

    assert (await client.delete(f"/api/v1/trips/{trip_id}/expenses/{exp_id}", headers=owner_h)).status_code == 204


@pytest.mark.parametrize(
    "endpoint_key",
    ["add_expense", "patch_expense", "delete_expense", "patch_limit"],
)
async def test_viewer_403_and_stranger_404_on_budget_writes(
    client, make_token, db_session, endpoint_key
):
    trip_id, _, _, owner_id, viewer_id, stranger_id = await _seed_trip(db_session)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='exp-owner@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='exp-viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='exp-stranger@travio.app')}"}

    exp_id = (
        await client.post(
            f"/api/v1/trips/{trip_id}/expenses",
            headers=owner_h,
            json={"title": "Taxi", "category": "transport", "amount": 500, "currency": "INR"},
        )
    ).json()["id"]
    ver = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]

    req_map = {
        "add_expense": (
            "POST",
            f"/api/v1/trips/{trip_id}/expenses",
            {"title": "X", "category": "other", "amount": 10, "currency": "INR"},
        ),
        "patch_expense": ("PATCH", f"/api/v1/trips/{trip_id}/expenses/{exp_id}", {"title": "Y"}),
        "delete_expense": ("DELETE", f"/api/v1/trips/{trip_id}/expenses/{exp_id}", None),
        "patch_limit": ("PATCH", f"/api/v1/trips/{trip_id}/budget-limit", {"budget_limit": 5000, "base_updated_at": ver}),
    }
    method, url, payload = req_map[endpoint_key]
    assert (await client.request(method, url, headers=viewer_h, json=payload)).status_code == 403
    assert (await client.request(method, url, headers=stranger_h, json=payload)).status_code == 404
