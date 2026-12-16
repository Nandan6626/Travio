from datetime import date, datetime, timedelta, timezone
import uuid
from sqlalchemy import select

from app.models.planning import PlanningSession
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember


async def test_create_list_patch_and_delete_trip(client, make_token, db_session):
    user_id = str(uuid.uuid4())
    other_id = str(uuid.uuid4())
    headers = {"Authorization": f"Bearer {make_token(sub=user_id, email='u1@travio.app')}"}
    other_headers = {"Authorization": f"Bearer {make_token(sub=other_id, email='u2@travio.app')}"}

    create_resp = await client.post(
        "/api/v1/trips",
        headers=headers,
        json={"title": "  Mysuru Weekend  ", "destination_name": "Mysuru", "travelers": 3},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    trip_id = uuid.UUID(created["id"])
    assert created["title"] == "Mysuru Weekend"
    assert created["my_role"] == "OWNER"
    assert created["day_count"] == 0
    assert created["stop_count"] == 0

    member = (
        await db_session.execute(
            select(TripMember).where(
                TripMember.trip_id == trip_id,
                TripMember.user_id == uuid.UUID(user_id),
            )
        )
    ).scalar_one()
    assert member.role == "OWNER"

    # Seed two days + stops + second older trip to verify ordering and counts
    day1 = TripDay(trip_id=trip_id, day_number=1, title="Day 1")
    day2 = TripDay(trip_id=trip_id, day_number=2, title="Day 2")
    db_session.add_all([day1, day2])
    await db_session.flush()
    db_session.add_all(
        [
            TripItem(day_id=day1.id, position=1, name="Palace", category="sights", lat=12.3, lon=76.6),
            TripItem(day_id=day2.id, position=1, name="Market", category="shopping", lat=12.31, lon=76.65),
        ]
    )
    trip_row = await db_session.get(Trip, trip_id)
    assert trip_row is not None
    trip_row.num_days = 2

    older = Trip(
        owner_id=uuid.UUID(user_id),
        title="Older Trip",
        num_days=1,
        travelers=2,
        updated_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    db_session.add(older)
    await db_session.flush()
    db_session.add(TripMember(trip_id=older.id, user_id=uuid.UUID(user_id), role="OWNER"))

    # Link a planning session to trip_id to check SET NULL on delete
    session = PlanningSession(
        user_id=uuid.UUID(user_id),
        title="Mysuru",
        status="READY",
        progress=100,
        prompt="2 days in Mysuru",
        snapshot_version=1,
        applied_trip_id=trip_id,
        applied_snapshot_version=1,
    )
    db_session.add(session)
    await db_session.commit()

    # List returns only user's trips newest first with day/stop counts
    list_resp = await client.get("/api/v1/trips?when=all", headers=headers)
    assert list_resp.status_code == 200
    items = list_resp.json()["items"]
    assert [i["title"] for i in items] == ["Mysuru Weekend", "Older Trip"]
    assert items[0]["day_count"] == 2
    assert items[0]["stop_count"] == 2

    assert (await client.get("/api/v1/trips?when=all", headers=other_headers)).json()["items"] == []

    # PATCH start_date recomputes day dates, and null clears them
    patch_resp = await client.patch(
        f"/api/v1/trips/{trip_id}",
        headers=headers,
        json={"start_date": "2026-12-20"},
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["start_date"] == "2026-12-20"
    assert patched["end_date"] == "2026-12-21"
    assert [d["date"] for d in patched["days"]] == ["2026-12-20", "2026-12-21"]

    clear_resp = await client.patch(
        f"/api/v1/trips/{trip_id}",
        headers=headers,
        json={"start_date": None},
    )
    assert clear_resp.status_code == 200
    assert [d["date"] for d in clear_resp.json()["days"]] == [None, None]

    # Validation 422 checks
    assert (await client.post("/api/v1/trips", headers=headers, json={"title": "   "})).status_code == 422
    assert (
        await client.post("/api/v1/trips", headers=headers, json={"title": "Ok", "travelers": 25})
    ).status_code == 422

    # DELETE cascades and nulls applied_trip_id
    session_id = session.id
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=headers)).status_code == 204
    db_session.expire_all()
    refreshed_session = await db_session.get(PlanningSession, session_id)
    assert refreshed_session is not None
    assert refreshed_session.applied_trip_id is None
    assert (await db_session.execute(select(TripDay).where(TripDay.trip_id == trip_id))).all() == []


async def test_trips_api_permissions_non_member_viewer_and_owner_only_delete(
    client, make_token, db_session
):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()

    db_session.add_all(
        [
            Profile(id=owner_id, email="api-owner@travio.app"),
            Profile(id=editor_id, email="api-editor@travio.app"),
            Profile(id=viewer_id, email="api-viewer@travio.app"),
            Profile(id=stranger_id, email="api-stranger@travio.app"),
        ]
    )
    await db_session.flush()

    trip = Trip(owner_id=owner_id, title="Permission Trip", num_days=1, travelers=2)
    db_session.add(trip)
    await db_session.flush()
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=editor_id, role="EDITOR"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    trip_id = trip.id

    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='api-owner@travio.app')}"}
    editor_h = {"Authorization": f"Bearer {make_token(sub=str(editor_id), email='api-editor@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='api-viewer@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='api-stranger@travio.app')}"}

    # Non-member gets 404 on get, patch, delete and does not see trip in list
    assert (await client.get("/api/v1/trips", headers=stranger_h)).json()["items"] == []
    assert (await client.get(f"/api/v1/trips/{trip_id}", headers=stranger_h)).status_code == 404
    assert (
        await client.patch(f"/api/v1/trips/{trip_id}", headers=stranger_h, json={"title": "Nope"})
    ).status_code == 404
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=stranger_h)).status_code == 404

    # Viewer can read, cannot edit (403), cannot delete (403)
    assert (await client.get(f"/api/v1/trips/{trip_id}", headers=viewer_h)).status_code == 200
    assert (
        await client.patch(f"/api/v1/trips/{trip_id}", headers=viewer_h, json={"title": "Viewer Edit"})
    ).status_code == 403
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=viewer_h)).status_code == 403

    # Editor can edit (200), cannot delete (403)
    assert (
        await client.patch(f"/api/v1/trips/{trip_id}", headers=editor_h, json={"title": "Editor Edit"})
    ).status_code == 200
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=editor_h)).status_code == 403

    # Only owner can delete (204)
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=owner_h)).status_code == 204
