from datetime import date, timedelta
import uuid
import pytest

from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember


def _headers(make_token, user_id: str | uuid.UUID, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(user_id), email=email)}"}


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("GET", f"/api/v1/trips/{uuid.uuid4()}/members", None),
        ("PATCH", f"/api/v1/trips/{uuid.uuid4()}/members/{uuid.uuid4()}", {"role": "VIEWER"}),
        ("DELETE", f"/api/v1/trips/{uuid.uuid4()}/members/{uuid.uuid4()}", None),
    ],
)
async def test_member_routes_require_auth(client, method, path, body):
    resp = await client.request(method, path, json=body)
    assert resp.status_code == 401


async def _seed_shared_trip(db_session):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="owner@travio.app", display_name="Asha"),
            Profile(id=editor_id, email="editor@travio.app", display_name="Vikram"),
            Profile(id=viewer_id, email="viewer@travio.app", display_name=None),
            Profile(id=stranger_id, email="stranger@travio.app", display_name="Rohan"),
        ]
    )
    await db_session.flush()
    trip = Trip(
        owner_id=owner_id,
        title="Hampi Circuit",
        destination_name="Hampi",
        start_date=date.today() + timedelta(days=5),
        num_days=1,
        travelers=3,
    )
    db_session.add(trip)
    await db_session.flush()
    day = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    db_session.add(day)
    await db_session.flush()
    item = TripItem(
        day_id=day.id,
        position=1,
        name="Virupaksha Temple",
        category="temples",
        lat=15.335,
        lon=76.46,
    )
    db_session.add(item)
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=editor_id, role="EDITOR"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    return trip.id, item.id, trip.updated_at, owner_id, editor_id, viewer_id, stranger_id


async def test_members_list_role_order_privacy_and_shared_trips_list(client, make_token, db_session):
    trip_id, _item_id, _upd, owner_id, editor_id, viewer_id, stranger_id = await _seed_shared_trip(
        db_session
    )
    viewer_h = _headers(make_token, viewer_id, "viewer@travio.app")
    stranger_h = _headers(make_token, stranger_id, "stranger@travio.app")

    # Viewer can list members, ordered OWNER -> EDITOR -> VIEWER, with no emails
    resp = await client.get(f"/api/v1/trips/{trip_id}/members", headers=viewer_h)
    assert resp.status_code == 200
    assert "owner@travio.app" not in resp.text
    assert "editor@travio.app" not in resp.text
    items = resp.json()["items"]
    assert [m["role"] for m in items] == ["OWNER", "EDITOR", "VIEWER"]
    assert items[0]["display_name"] == "Asha"
    assert items[2]["display_name"] == "Travio traveller"
    assert [m["is_you"] for m in items] == [False, False, True]

    # Shared trip appears in viewer's GET /trips with my_role + owner_name + upcoming count
    viewer_trips = (await client.get("/api/v1/trips", headers=viewer_h, params={"when": "upcoming"})).json()
    assert viewer_trips["counts"]["upcoming"] == 1
    assert len(viewer_trips["items"]) == 1
    assert viewer_trips["items"][0]["id"] == str(trip_id)
    assert viewer_trips["items"][0]["my_role"] == "VIEWER"
    assert viewer_trips["items"][0]["owner_name"] == "Asha"

    # Stranger gets 404 on all member routes
    assert (await client.get(f"/api/v1/trips/{trip_id}/members", headers=stranger_h)).status_code == 404
    assert (
        await client.patch(
            f"/api/v1/trips/{trip_id}/members/{editor_id}",
            headers=stranger_h,
            json={"role": "VIEWER"},
        )
    ).status_code == 404
    assert (
        await client.delete(f"/api/v1/trips/{trip_id}/members/{editor_id}", headers=stranger_h)
    ).status_code == 404


async def test_member_role_change_remove_and_leave_rules(client, make_token, db_session):
    trip_id, item_id, upd, owner_id, editor_id, viewer_id, _ = await _seed_shared_trip(db_session)
    owner_h = _headers(make_token, owner_id, "owner@travio.app")
    editor_h = _headers(make_token, editor_id, "editor@travio.app")
    viewer_h = _headers(make_token, viewer_id, "viewer@travio.app")

    # Owner changes EDITOR -> VIEWER; user loses write rights immediately
    demote = await client.patch(
        f"/api/v1/trips/{trip_id}/members/{editor_id}",
        headers=owner_h,
        json={"role": "VIEWER"},
    )
    assert demote.status_code == 200
    assert demote.json()["role"] == "VIEWER"

    edit_attempt = await client.patch(
        f"/api/v1/trips/{trip_id}/items/{item_id}",
        headers=editor_h,
        json={"base_updated_at": upd.isoformat(), "notes": "Blocked"},
    )
    assert edit_attempt.status_code == 403
    assert edit_attempt.json()["code"] == "forbidden"

    # Cannot change owner role -> 409
    bad_owner_role = await client.patch(
        f"/api/v1/trips/{trip_id}/members/{owner_id}",
        headers=owner_h,
        json={"role": "EDITOR"},
    )
    assert bad_owner_role.status_code == 409
    assert bad_owner_role.json()["code"] == "cannot_change_owner"

    # Owner cannot leave -> 409 owner_cannot_leave
    owner_leave = await client.delete(f"/api/v1/trips/{trip_id}/members/{owner_id}", headers=owner_h)
    assert owner_leave.status_code == 409
    assert owner_leave.json()["code"] == "owner_cannot_leave"

    # VIEWER removing someone else -> 403
    non_owner_remove = await client.delete(
        f"/api/v1/trips/{trip_id}/members/{editor_id}", headers=viewer_h
    )
    assert non_owner_remove.status_code == 403
    assert non_owner_remove.json()["code"] == "forbidden"

    # VIEWER leaves -> 204 and trip disappears from their /trips (items and counts) + 404 on trip detail
    leave_resp = await client.delete(f"/api/v1/trips/{trip_id}/members/{viewer_id}", headers=viewer_h)
    assert leave_resp.status_code == 204
    assert (await client.get(f"/api/v1/trips/{trip_id}", headers=viewer_h)).status_code == 404
    viewer_list_after = (await client.get("/api/v1/trips", headers=viewer_h, params={"when": "all"})).json()
    assert viewer_list_after["items"] == []
    assert viewer_list_after["counts"] == {"upcoming": 0, "past": 0, "undated": 0}

    # Owner removes demoted member -> 204 and member gets 404 + removed from /trips (items and counts)
    remove_resp = await client.delete(f"/api/v1/trips/{trip_id}/members/{editor_id}", headers=owner_h)
    assert remove_resp.status_code == 204
    assert (await client.get(f"/api/v1/trips/{trip_id}", headers=editor_h)).status_code == 404
    editor_list_after = (await client.get("/api/v1/trips", headers=editor_h, params={"when": "all"})).json()
    assert editor_list_after["items"] == []
    assert editor_list_after["counts"] == {"upcoming": 0, "past": 0, "undated": 0}
