from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid
import pytest
from fastapi.routing import APIRoute

from app.api.deps import get_duffel_client, get_fx_client, get_osrm_client
from app.main import app
from app.models.expense import TripExpense
from app.models.planning import PlanningSession
from app.models.profile import Profile
from app.models.travel import TripFlight, TripStay
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.models.trip_invite import TripInvite
from app.models.trip_social import TripComment
from app.schemas.travel import FlightOfferOut, FlightSliceOut
from app.services.fx import FxRates
from app.services.invites import hash_token
from app.services.trips.access import ROLE_RANK

# Explicit minimum role for EVERY route whose path contains "{trip_id}".
# Adding a new {trip_id} route without adding it here will fail test_all_trip_routes_listed_in_matrix.
MATRIX: dict[tuple[str, str], str] = {
    ("GET", "/api/v1/trips/{trip_id}"): "VIEWER",
    ("PATCH", "/api/v1/trips/{trip_id}"): "EDITOR",
    ("DELETE", "/api/v1/trips/{trip_id}"): "OWNER",
    ("POST", "/api/v1/trips/{trip_id}/days"): "EDITOR",
    ("PATCH", "/api/v1/trips/{trip_id}/days/{day_id}"): "EDITOR",
    ("DELETE", "/api/v1/trips/{trip_id}/days/{day_id}"): "EDITOR",
    ("POST", "/api/v1/trips/{trip_id}/days/{day_id}/items"): "EDITOR",
    ("PATCH", "/api/v1/trips/{trip_id}/items/{item_id}"): "EDITOR",
    ("DELETE", "/api/v1/trips/{trip_id}/items/{item_id}"): "EDITOR",
    ("PUT", "/api/v1/trips/{trip_id}/days/{day_id}/order"): "EDITOR",
    ("POST", "/api/v1/trips/{trip_id}/invites"): "OWNER",
    ("GET", "/api/v1/trips/{trip_id}/invites"): "OWNER",
    ("DELETE", "/api/v1/trips/{trip_id}/invites/{invite_id}"): "OWNER",
    ("GET", "/api/v1/trips/{trip_id}/members"): "VIEWER",
    ("PATCH", "/api/v1/trips/{trip_id}/members/{user_id}"): "OWNER",
    ("DELETE", "/api/v1/trips/{trip_id}/members/{user_id}"): "OWNER",
    ("GET", "/api/v1/trips/{trip_id}/travel"): "VIEWER",
    ("POST", "/api/v1/trips/{trip_id}/flights/search"): "EDITOR",
    ("POST", "/api/v1/trips/{trip_id}/flights"): "EDITOR",
    ("POST", "/api/v1/trips/{trip_id}/flights/{flight_id}/refresh"): "EDITOR",
    ("DELETE", "/api/v1/trips/{trip_id}/flights/{flight_id}"): "EDITOR",
    ("POST", "/api/v1/trips/{trip_id}/stays"): "EDITOR",
    ("PATCH", "/api/v1/trips/{trip_id}/stays/{stay_id}"): "EDITOR",
    ("DELETE", "/api/v1/trips/{trip_id}/stays/{stay_id}"): "EDITOR",
    ("GET", "/api/v1/trips/{trip_id}/budget"): "VIEWER",
    ("PATCH", "/api/v1/trips/{trip_id}/budget-limit"): "EDITOR",
    ("GET", "/api/v1/trips/{trip_id}/expenses"): "VIEWER",
    ("POST", "/api/v1/trips/{trip_id}/expenses"): "EDITOR",
    ("PATCH", "/api/v1/trips/{trip_id}/expenses/{expense_id}"): "EDITOR",
    ("DELETE", "/api/v1/trips/{trip_id}/expenses/{expense_id}"): "EDITOR",
    ("GET", "/api/v1/trips/{trip_id}/comments"): "VIEWER",
    ("POST", "/api/v1/trips/{trip_id}/comments"): "VIEWER",
    ("PATCH", "/api/v1/trips/{trip_id}/comments/{comment_id}"): "VIEWER",
    ("DELETE", "/api/v1/trips/{trip_id}/comments/{comment_id}"): "VIEWER",
    ("PUT", "/api/v1/trips/{trip_id}/items/{item_id}/vote"): "VIEWER",
    ("DELETE", "/api/v1/trips/{trip_id}/items/{item_id}/vote"): "VIEWER",
    ("GET", "/api/v1/trips/{trip_id}/social"): "VIEWER",
    ("GET", "/api/v1/trips/{trip_id}/sharing"): "VIEWER",
    ("PUT", "/api/v1/trips/{trip_id}/sharing"): "OWNER",
    ("POST", "/api/v1/trips/{trip_id}/sharing/reset"): "OWNER",
}


def _walk_routes(routes, prefix: str = "") -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for route in routes:
        if hasattr(route, "original_router"):
            inc_prefix = prefix + (getattr(getattr(route, "include_context", None), "prefix", "") or "")
            found |= _walk_routes(route.original_router.routes, inc_prefix)
        elif hasattr(route, "routes"):
            found |= _walk_routes(route.routes, prefix + (getattr(route, "path", "") or ""))
        elif hasattr(route, "methods") and hasattr(route, "path"):
            full_path = prefix + route.path
            if "{trip_id}" in full_path:
                for method in route.methods:
                    if method not in {"HEAD", "OPTIONS"}:
                        found.add((method, full_path))
    return found


def _discover_trip_routes() -> set[tuple[str, str]]:
    return _walk_routes(app.routes)


def test_all_trip_routes_listed_in_matrix():
    discovered = _discover_trip_routes()
    assert discovered == set(MATRIX.keys())


class _StubDuffel:
    async def search_offers(self, *args, **kwargs):
        return []

    async def get_offer(self, offer_id: str) -> FlightOfferOut:
        now = datetime.now(timezone.utc)
        return FlightOfferOut(
            offer_id=offer_id,
            live_mode=False,
            owner_name="IndiGo",
            owner_iata="6E",
            total_amount="4500.00",
            total_currency="INR",
            expires_at=now + timedelta(hours=2),
            slices=[
                FlightSliceOut(
                    origin_iata="BLR",
                    destination_iata="GOI",
                    departure_at=now + timedelta(days=3),
                    arrival_at=now + timedelta(days=3, hours=1),
                    carrier_names=["IndiGo"],
                    flight_numbers=["6E 101"],
                )
            ],
        )


class _StubFx:
    async def get_rates(self, base: str) -> FxRates:
        return FxRates(base=base, date="2026-12-18", rates={base: Decimal("1")})


class _StubOsrm:
    async def route(self, points):
        return None


async def _seed_scenario(db_session):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    target_member_id = uuid.uuid4()

    db_session.add_all(
        [
            Profile(id=owner_id, email=f"o-{owner_id}@travio.app", display_name="Owner"),
            Profile(id=editor_id, email=f"e-{editor_id}@travio.app", display_name="Editor"),
            Profile(id=viewer_id, email=f"v-{viewer_id}@travio.app", display_name="Viewer"),
            Profile(id=stranger_id, email=f"s-{stranger_id}@travio.app", display_name="Stranger"),
            Profile(id=target_member_id, email=f"t-{target_member_id}@travio.app", display_name="Target"),
        ]
    )
    await db_session.flush()

    trip = Trip(
        owner_id=owner_id,
        title="Matrix Trip",
        destination_name="Goa",
        num_days=1,
        travelers=2,
        currency="INR",
        share_token=f"matrix_{uuid.uuid4().hex}",
        share_enabled_at=datetime.now(timezone.utc),
        share_show_budget=False,
    )
    db_session.add(trip)
    await db_session.flush()

    day = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    db_session.add(day)
    await db_session.flush()

    item = TripItem(
        day_id=day.id,
        position=1,
        name="Fort Aguada",
        category="sights",
        lat=15.492,
        lon=73.773,
    )
    db_session.add(item)

    invite = TripInvite(
        trip_id=trip.id,
        created_by=owner_id,
        role="VIEWER",
        token_hash=hash_token("tok-" + str(uuid.uuid4())),
        expires_at=datetime.now(timezone.utc) + timedelta(days=5),
        max_uses=5,
    )
    db_session.add(invite)

    flight = TripFlight(
        trip_id=trip.id,
        offer_id=f"off_{uuid.uuid4().hex}",
        owner_name="IndiGo",
        total_amount="4500.00",
        total_currency="INR",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        snapshot_json={"slices": []},
    )
    db_session.add(flight)

    stay = TripStay(
        trip_id=trip.id,
        name="Sea View Villa",
        lat=15.5,
        lon=73.8,
        check_in=date(2027, 2, 1),
        check_out=date(2027, 2, 3),
        currency="INR",
    )
    db_session.add(stay)

    expense = TripExpense(
        trip_id=trip.id,
        created_by=owner_id,
        title="Taxi",
        category="transport",
        amount=Decimal("500.00"),
        currency="INR",
    )
    db_session.add(expense)

    comments_by_role = {
        role_name: TripComment(
            trip_id=trip.id,
            day_id=day.id,
            author_id=uid,
            body=f"Seed comment for {role_name}",
        )
        for role_name, uid in {
            "OWNER": owner_id,
            "EDITOR": editor_id,
            "VIEWER": viewer_id,
            "STRANGER": stranger_id,
        }.items()
    }
    db_session.add_all(list(comments_by_role.values()))

    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=editor_id, role="EDITOR"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
            TripMember(trip_id=trip.id, user_id=target_member_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    await db_session.refresh(trip)

    return {
        "trip": trip,
        "day": day,
        "item": item,
        "invite": invite,
        "flight": flight,
        "stay": stay,
        "expense": expense,
        "comments_by_role": comments_by_role,
        "target_member_id": target_member_id,
        "users": {
            "OWNER": owner_id,
            "EDITOR": editor_id,
            "VIEWER": viewer_id,
            "STRANGER": stranger_id,
        },
    }


def _build_request(method: str, path_template: str, ctx: dict, role_name: str):
    trip = ctx["trip"]
    ts = trip.updated_at.isoformat()
    comment_for_role = ctx["comments_by_role"][role_name]
    url = (
        path_template.replace("{trip_id}", str(trip.id))
        .replace("{day_id}", str(ctx["day"].id))
        .replace("{item_id}", str(ctx["item"].id))
        .replace("{invite_id}", str(ctx["invite"].id))
        .replace("{user_id}", str(ctx["target_member_id"]))
        .replace("{flight_id}", str(ctx["flight"].id))
        .replace("{stay_id}", str(ctx["stay"].id))
        .replace("{expense_id}", str(ctx["expense"].id))
        .replace("{comment_id}", str(comment_for_role.id))
    )
    params = {}
    body = None
    if method == "PATCH" and path_template == "/api/v1/trips/{trip_id}":
        body = {"base_updated_at": ts, "title": "Updated Matrix Trip"}
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/days":
        body = {"base_updated_at": ts, "title": "Extra Day"}
    elif method == "PATCH" and path_template == "/api/v1/trips/{trip_id}/days/{day_id}":
        body = {"base_updated_at": ts, "title": "Renamed Day"}
    elif method in {"DELETE"} and path_template in {
        "/api/v1/trips/{trip_id}/days/{day_id}",
        "/api/v1/trips/{trip_id}/items/{item_id}",
    }:
        params = {"base_updated_at": ts}
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/days/{day_id}/items":
        body = {
            "base_updated_at": ts,
            "name": "New Stop",
            "category": "sights",
            "lat": 15.51,
            "lon": 73.79,
        }
    elif method == "PATCH" and path_template == "/api/v1/trips/{trip_id}/items/{item_id}":
        body = {"base_updated_at": ts, "notes": "Updated"}
    elif method == "PUT" and path_template == "/api/v1/trips/{trip_id}/days/{day_id}/order":
        body = {"base_updated_at": ts, "item_ids": [str(ctx["item"].id)]}
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/invites":
        body = {"role": "VIEWER"}
    elif method == "PATCH" and path_template == "/api/v1/trips/{trip_id}/members/{user_id}":
        body = {"role": "EDITOR"}
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/flights/search":
        body = {
            "origin": "BLR",
            "destination": "GOI",
            "departure_date": "2027-02-01",
            "adults": 1,
        }
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/flights":
        body = {"offer_id": f"off_{uuid.uuid4().hex}"}
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/stays":
        body = {
            "name": "Resort",
            "lat": 15.5,
            "lon": 73.8,
            "check_in": "2027-02-01",
            "check_out": "2027-02-03",
        }
    elif method == "PATCH" and path_template == "/api/v1/trips/{trip_id}/stays/{stay_id}":
        body = {"notes": "Nice pool"}
    elif method == "PATCH" and path_template == "/api/v1/trips/{trip_id}/budget-limit":
        body = {"base_updated_at": ts, "budget_limit": "15000.00"}
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/expenses":
        body = {"title": "Snacks", "category": "food", "amount": "200.00", "currency": "INR"}
    elif method == "PATCH" and path_template == "/api/v1/trips/{trip_id}/expenses/{expense_id}":
        body = {"title": "Coffee"}
    elif method == "GET" and path_template == "/api/v1/trips/{trip_id}/comments":
        params = {"day_id": str(ctx["day"].id)}
    elif method == "POST" and path_template == "/api/v1/trips/{trip_id}/comments":
        body = {"day_id": str(ctx["day"].id), "body": "Looks fun!"}
    elif method == "PATCH" and path_template == "/api/v1/trips/{trip_id}/comments/{comment_id}":
        body = {"body": "Edited by permission check"}
    elif method == "PUT" and path_template == "/api/v1/trips/{trip_id}/sharing":
        body = {"enabled": True, "show_budget": True}

    return url, params, body


@pytest.mark.parametrize("route_key,min_role", list(MATRIX.items()))
async def test_permission_matrix_every_trip_route(client, make_token, db_session, route_key, min_role):
    method, path_template = route_key
    app.dependency_overrides[get_duffel_client] = lambda: _StubDuffel()
    app.dependency_overrides[get_fx_client] = lambda: _StubFx()
    app.dependency_overrides[get_osrm_client] = lambda: _StubOsrm()
    try:
        for role_name in ("STRANGER", "VIEWER", "EDITOR", "OWNER"):
            ctx = await _seed_scenario(db_session)
            uid = ctx["users"][role_name]
            headers = {"Authorization": f"Bearer {make_token(sub=str(uid), email=f'{uid}@travio.app')}"}
            url, params, body = _build_request(method, path_template, ctx, role_name)
            resp = await client.request(method, url, headers=headers, params=params, json=body)

            if role_name == "STRANGER":
                assert resp.status_code == 404, f"{route_key} as STRANGER got {resp.status_code}: {resp.text}"
            elif ROLE_RANK[role_name] < ROLE_RANK[min_role]:
                assert resp.status_code == 403, f"{route_key} as {role_name} got {resp.status_code}: {resp.text}"
                assert resp.json().get("code") == "forbidden"
            else:
                assert resp.status_code not in {401, 403, 404}, (
                    f"{route_key} as allowed {role_name} failed with {resp.status_code}: {resp.text}"
                )
    finally:
        app.dependency_overrides.pop(get_duffel_client, None)
        app.dependency_overrides.pop(get_fx_client, None)
        app.dependency_overrides.pop(get_osrm_client, None)


async def test_apply_plan_to_existing_trip_enforces_editor_role(client, make_token, db_session):
    ctx = await _seed_scenario(db_session)
    trip_id = ctx["trip"].id
    viewer_id = ctx["users"]["VIEWER"]
    editor_id = ctx["users"]["EDITOR"]

    snapshot = {
        "schema_version": 1,
        "title": "Applied Plan",
        "destination": {"name": "Goa", "lat": 15.5, "lon": 73.8},
        "num_days": 1,
        "travelers": 2,
        "currency": "INR",
        "budget": {
            "total_estimate": 5000,
            "per_person": 2500,
            "breakdown": {"stay": 3000, "food": 1000, "transport": 500, "activities": 500, "other": 0},
        },
        "days": [
            {
                "day": 1,
                "title": "Day 1",
                "summary": "Beach",
                "stops": [
                    {
                        "id": "d1s1",
                        "order": 1,
                        "name": "Baga Beach",
                        "category": "nature",
                        "lat": 15.55,
                        "lon": 73.75,
                        "start_time": "09:00",
                        "duration_min": 90,
                    }
                ],
            }
        ],
        "warnings": [],
        "assumptions": [],
    }

    s_viewer = PlanningSession(
        user_id=viewer_id,
        title="1 day Goa",
        prompt="1 day Goa",
        status="READY",
        snapshot=snapshot,
        snapshot_version=1,
    )
    s_editor = PlanningSession(
        user_id=editor_id,
        title="1 day Goa",
        prompt="1 day Goa",
        status="READY",
        snapshot=snapshot,
        snapshot_version=1,
    )
    db_session.add_all([s_viewer, s_editor])
    await db_session.commit()
    s_viewer_id = s_viewer.id
    s_editor_id = s_editor.id

    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email=f'{viewer_id}@travio.app')}"}
    editor_h = {"Authorization": f"Bearer {make_token(sub=str(editor_id), email=f'{editor_id}@travio.app')}"}

    v_resp = await client.post(
        f"/api/v1/plan/sessions/{s_viewer_id}/apply",
        headers=viewer_h,
        json={"target": "existing", "trip_id": str(trip_id), "on_conflict": "replace_days"},
    )
    assert v_resp.status_code == 403
    assert v_resp.json()["code"] == "forbidden"

    e_resp = await client.post(
        f"/api/v1/plan/sessions/{s_editor_id}/apply",
        headers=editor_h,
        json={"target": "existing", "trip_id": str(trip_id), "on_conflict": "replace_days"},
    )
    assert e_resp.status_code == 200
    assert e_resp.json()["trip_id"] == str(trip_id)
