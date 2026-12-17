from datetime import date
import uuid
import httpx
import pytest

from app.api.deps import get_osrm_client
from app.core.config import Settings
from app.main import app
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.services.cache import TTLCache
from app.services.osrm import OsrmClient


@pytest.fixture
def failing_osrm():
    transport = httpx.MockTransport(lambda _req: httpx.Response(503))
    http = httpx.AsyncClient(transport=transport)
    osrm = OsrmClient(http, Settings(), cache=TTLCache(maxsize=50, ttl=60), min_interval_seconds=0.0)
    app.dependency_overrides[get_osrm_client] = lambda: osrm
    yield osrm
    app.dependency_overrides.pop(get_osrm_client, None)


async def _seed_editable_trip(db_session, *, num_days: int = 2, start_date: date | None = date(2026, 12, 20)):
    owner_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    other_trip_owner = uuid.uuid4()

    db_session.add_all(
        [
            Profile(id=owner_id, email="edit-owner@travio.app"),
            Profile(id=viewer_id, email="edit-viewer@travio.app"),
            Profile(id=stranger_id, email="edit-stranger@travio.app"),
            Profile(id=other_trip_owner, email="edit-other@travio.app"),
        ]
    )
    await db_session.flush()

    trip = Trip(
        owner_id=owner_id,
        title="Goa Trip",
        destination_name="Goa",
        start_date=start_date,
        num_days=num_days,
        travelers=2,
    )
    other_trip = Trip(owner_id=other_trip_owner, title="Other Trip", num_days=1, travelers=2)
    db_session.add_all([trip, other_trip])
    await db_session.flush()

    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
            TripMember(trip_id=other_trip.id, user_id=other_trip_owner, role="OWNER"),
        ]
    )
    days = []
    for n in range(1, num_days + 1):
        d = TripDay(
            trip_id=trip.id,
            day_number=n,
            date=date(2026, 12, 20 + n - 1) if start_date else None,
            title=f"Day {n}",
        )
        days.append(d)
    other_day = TripDay(trip_id=other_trip.id, day_number=1, title="Other Day 1")
    db_session.add_all([*days, other_day])
    await db_session.flush()

    other_item = TripItem(day_id=other_day.id, position=1, name="Other Stop", category="sights", lat=15.3, lon=73.8)
    db_session.add(other_item)
    await db_session.commit()

    return trip.id, [d.id for d in days], owner_id, viewer_id, stranger_id, other_item.id


async def test_days_and_items_crud_permissions_and_limits(
    client, make_token, db_session, failing_osrm
):
    trip_id, day_ids, owner_id, viewer_id, stranger_id, foreign_item_id = await _seed_editable_trip(
        db_session, num_days=3
    )

    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='edit-owner@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='edit-viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='edit-stranger@travio.app')}"}

    detail = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()
    ver = detail["updated_at"]

    # Add day 4 -> inherits date 2026-12-23
    add_day_resp = await client.post(
        f"/api/v1/trips/{trip_id}/days",
        headers=owner_h,
        json={"base_updated_at": ver, "title": "South Goa"},
    )
    assert add_day_resp.status_code == 200
    d_json = add_day_resp.json()
    assert d_json["num_days"] == 4
    assert d_json["days"][3]["title"] == "South Goa"
    assert d_json["days"][3]["date"] == "2026-12-23"
    ver = d_json["updated_at"]

    # Rename day 2
    ren_resp = await client.patch(
        f"/api/v1/trips/{trip_id}/days/{day_ids[1]}",
        headers=owner_h,
        json={"base_updated_at": ver, "title": "North Beaches", "summary": "Relax"},
    )
    assert ren_resp.status_code == 200
    assert ren_resp.json()["days"][1]["title"] == "North Beaches"
    ver = ren_resp.json()["updated_at"]

    # Delete middle day (day 2) -> later days shift down and re-date cleanly
    del_day_resp = await client.delete(
        f"/api/v1/trips/{trip_id}/days/{day_ids[1]}?base_updated_at={ver}",
        headers=owner_h,
    )
    assert del_day_resp.status_code == 200
    after_del_day = del_day_resp.json()
    assert after_del_day["num_days"] == 3
    assert [d["day_number"] for d in after_del_day["days"]] == [1, 2, 3]
    assert [d["date"] for d in after_del_day["days"]] == ["2026-12-20", "2026-12-21", "2026-12-22"]
    assert after_del_day["days"][2]["title"] == "South Goa"
    ver = after_del_day["updated_at"]

    # Add items: first at end, then insert at position 1
    add1 = await client.post(
        f"/api/v1/trips/{trip_id}/days/{day_ids[0]}/items",
        headers=owner_h,
        json={
            "base_updated_at": ver,
            "name": "Fort Aguada",
            "category": "sights",
            "lat": 15.4924,
            "lon": 73.7737,
            "start_time": "11:00",
            "duration_min": 90,
        },
    )
    assert add1.status_code == 200
    ver = add1.json()["updated_at"]

    add2 = await client.post(
        f"/api/v1/trips/{trip_id}/days/{day_ids[0]}/items",
        headers=owner_h,
        json={
            "base_updated_at": ver,
            "name": "Candolim Beach",
            "category": "nature",
            "lat": 15.5180,
            "lon": 73.7626,
            "start_time": "08:30",
            "position": 1,
        },
    )
    assert add2.status_code == 200
    items_d1 = add2.json()["days"][0]["items"]
    assert [(i["position"], i["name"]) for i in items_d1] == [
        (1, "Candolim Beach"),
        (2, "Fort Aguada"),
    ]
    item1_id = items_d1[0]["id"]
    ver = add2.json()["updated_at"]

    # Update item time, notes, cost -> cost_kind estimated; invalid time -> 422
    assert (
        await client.patch(
            f"/api/v1/trips/{trip_id}/items/{item1_id}",
            headers=owner_h,
            json={"base_updated_at": ver, "start_time": "25:00"},
        )
    ).status_code == 422

    upd_item = await client.patch(
        f"/api/v1/trips/{trip_id}/items/{item1_id}",
        headers=owner_h,
        json={
            "base_updated_at": ver,
            "start_time": "09:15",
            "duration_min": 60,
            "cost_estimate": 200.0,
            "notes": "Morning walk",
        },
    )
    assert upd_item.status_code == 200
    updated_first = upd_item.json()["days"][0]["items"][0]
    assert updated_first["start_time"] == "09:15"
    assert updated_first["cost_estimate"] == 200.0
    assert updated_first["cost_kind"] == "estimated"
    assert updated_first["notes"] == "Morning walk"
    ver = upd_item.json()["updated_at"]

    # Delete first item -> remaining item renumbered to position 1
    del_item_resp = await client.delete(
        f"/api/v1/trips/{trip_id}/items/{item1_id}?base_updated_at={ver}",
        headers=owner_h,
    )
    assert del_item_resp.status_code == 200
    rem = del_item_resp.json()["days"][0]["items"]
    assert [(i["position"], i["name"]) for i in rem] == [(1, "Fort Aguada")]
    ver = del_item_resp.json()["updated_at"]

    # Permission checks: viewer -> 403, stranger -> 404, foreign item -> 404
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/days",
            headers=viewer_h,
            json={"base_updated_at": ver},
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/trips/{trip_id}/items/{rem[0]['id']}",
            headers=viewer_h,
            json={"base_updated_at": ver, "name": "Hack"},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/days",
            headers=stranger_h,
            json={"base_updated_at": ver},
        )
    ).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/trips/{trip_id}/items/{foreign_item_id}",
            headers=owner_h,
            json={"base_updated_at": ver, "name": "Other"},
        )
    ).status_code == 404


async def test_limits_too_many_days_and_stops(client, make_token, db_session, failing_osrm):
    trip_id, day_ids, owner_id, *_ = await _seed_editable_trip(db_session, num_days=30, start_date=None)
    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='edit-owner@travio.app')}"}

    for pos in range(1, 16):
        db_session.add(
            TripItem(
                day_id=day_ids[0],
                position=pos,
                name=f"Stop {pos}",
                category="sights",
                lat=15.3 + pos * 0.001,
                lon=73.8,
            )
        )
    await db_session.commit()

    ver = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]

    days_limit_resp = await client.post(
        f"/api/v1/trips/{trip_id}/days",
        headers=owner_h,
        json={"base_updated_at": ver},
    )
    assert days_limit_resp.status_code == 409
    assert days_limit_resp.json()["code"] == "too_many_days"

    stops_limit_resp = await client.post(
        f"/api/v1/trips/{trip_id}/days/{day_ids[0]}/items",
        headers=owner_h,
        json={
            "base_updated_at": ver,
            "name": "Stop 16",
            "category": "food",
            "lat": 15.4,
            "lon": 73.8,
        },
    )
    assert stops_limit_resp.status_code == 409
    assert stops_limit_resp.json()["code"] == "too_many_stops"


async def test_delete_middle_first_last_and_only_day_edge_cases(
    client, make_token, db_session, failing_osrm
):
    trip_id, day_ids, owner_id, *_ = await _seed_editable_trip(
        db_session, num_days=4, start_date=date(2026, 12, 20)
    )
    db_session.add(
        TripItem(
            day_id=day_ids[2],
            position=1,
            name="Day 3 Keeper",
            category="sights",
            lat=15.4,
            lon=73.8,
        )
    )
    db_session.add(
        TripItem(
            day_id=day_ids[3],
            position=1,
            name="Day 4 Tail",
            category="food",
            lat=15.2,
            lon=73.9,
        )
    )
    await db_session.commit()

    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='edit-owner@travio.app')}"}
    ver = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]

    # Delete middle day (day 2) -> days 3 and 4 shift to 2 and 3, dates recompute, items stay with their days
    r1 = await client.delete(
        f"/api/v1/trips/{trip_id}/days/{day_ids[1]}?base_updated_at={ver}",
        headers=owner_h,
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["num_days"] == 3
    assert [(d["day_number"], d["date"], [i["name"] for i in d["items"]]) for d in d1["days"]] == [
        (1, "2026-12-20", []),
        (2, "2026-12-21", ["Day 3 Keeper"]),
        (3, "2026-12-22", ["Day 4 Tail"]),
    ]
    ver = d1["updated_at"]

    # Delete last day (now day 3 / day_ids[3])
    r2 = await client.delete(
        f"/api/v1/trips/{trip_id}/days/{day_ids[3]}?base_updated_at={ver}",
        headers=owner_h,
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["num_days"] == 2
    assert [(d["day_number"], d["date"], [i["name"] for i in d["items"]]) for d in d2["days"]] == [
        (1, "2026-12-20", []),
        (2, "2026-12-21", ["Day 3 Keeper"]),
    ]
    ver = d2["updated_at"]

    # Delete first day (day_ids[0]) -> day 2 shifts to day 1 with start_date and item intact
    r3 = await client.delete(
        f"/api/v1/trips/{trip_id}/days/{day_ids[0]}?base_updated_at={ver}",
        headers=owner_h,
    )
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["num_days"] == 1
    assert [(d["day_number"], d["date"], [i["name"] for i in d["items"]]) for d in d3["days"]] == [
        (1, "2026-12-20", ["Day 3 Keeper"]),
    ]
    ver = d3["updated_at"]

    # Delete the only remaining day (day_ids[2]) -> num_days == 0, days == []
    r4 = await client.delete(
        f"/api/v1/trips/{trip_id}/days/{day_ids[2]}?base_updated_at={ver}",
        headers=owner_h,
    )
    assert r4.status_code == 200
    d4 = r4.json()
    assert d4["num_days"] == 0
    assert d4["days"] == []


@pytest.mark.parametrize(
    "endpoint_key",
    [
        "add_day",
        "patch_day",
        "delete_day",
        "add_item",
        "patch_item",
        "delete_item",
        "put_order",
        "patch_trip",
    ],
)
async def test_viewer_403_and_stranger_404_on_all_write_endpoints(
    client, make_token, db_session, failing_osrm, endpoint_key
):
    trip_id, day_ids, owner_id, viewer_id, stranger_id, _ = await _seed_editable_trip(
        db_session, num_days=1
    )
    item = TripItem(
        day_id=day_ids[0],
        position=1,
        name="Initial Stop",
        category="sights",
        lat=15.4,
        lon=73.8,
    )
    db_session.add(item)
    await db_session.commit()

    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='edit-owner@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='edit-viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='edit-stranger@travio.app')}"}

    ver = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()["updated_at"]
    day_id = day_ids[0]

    requests_map = {
        "add_day": ("POST", f"/api/v1/trips/{trip_id}/days", {"base_updated_at": ver, "title": "X"}),
        "patch_day": ("PATCH", f"/api/v1/trips/{trip_id}/days/{day_id}", {"base_updated_at": ver, "title": "X"}),
        "delete_day": ("DELETE", f"/api/v1/trips/{trip_id}/days/{day_id}?base_updated_at={ver}", None),
        "add_item": (
            "POST",
            f"/api/v1/trips/{trip_id}/days/{day_id}/items",
            {"base_updated_at": ver, "name": "New", "category": "food", "lat": 15.4, "lon": 73.8},
        ),
        "patch_item": ("PATCH", f"/api/v1/trips/{trip_id}/items/{item.id}", {"base_updated_at": ver, "name": "Y"}),
        "delete_item": ("DELETE", f"/api/v1/trips/{trip_id}/items/{item.id}?base_updated_at={ver}", None),
        "put_order": (
            "PUT",
            f"/api/v1/trips/{trip_id}/days/{day_id}/order",
            {"base_updated_at": ver, "item_ids": [str(item.id)]},
        ),
        "patch_trip": ("PATCH", f"/api/v1/trips/{trip_id}", {"base_updated_at": ver, "title": "Hacked"}),
    }

    method, url, payload = requests_map[endpoint_key]
    viewer_resp = await client.request(method, url, headers=viewer_h, json=payload)
    assert viewer_resp.status_code == 403

    stranger_resp = await client.request(method, url, headers=stranger_h, json=payload)
    assert stranger_resp.status_code == 404
