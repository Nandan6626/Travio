from datetime import datetime, timezone
import uuid

from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripMember
from app.services.trips.editing import check_not_stale


async def test_stale_write_returns_409_and_refresh_token_succeeds(
    client, make_token, db_session
):
    owner_id = uuid.uuid4()
    db_session.add(Profile(id=owner_id, email="stale@travio.app"))
    await db_session.flush()

    naive_utc = datetime(2026, 12, 16, 12, 0, 0, 123456)
    trip = Trip(
        owner_id=owner_id,
        title="Concurrent Trip",
        num_days=1,
        travelers=2,
        updated_at=naive_utc,
    )
    db_session.add(trip)
    await db_session.flush()
    db_session.add(TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"))
    day = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    db_session.add(day)
    await db_session.commit()

    # Naive SQLite datetime matches UTC millisecond-rounded equivalent
    check_not_stale(trip, datetime(2026, 12, 16, 12, 0, 0, 123999, tzinfo=timezone.utc))

    headers = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='stale@travio.app')}"}
    initial = (await client.get(f"/api/v1/trips/{trip.id}", headers=headers)).json()
    base_ts = initial["updated_at"]

    # First edit succeeds and advances updated_at
    first_edit = await client.patch(
        f"/api/v1/trips/{trip.id}/days/{day.id}",
        headers=headers,
        json={"base_updated_at": base_ts, "title": "First Update"},
    )
    assert first_edit.status_code == 200
    fresh_ts = first_edit.json()["updated_at"]
    assert fresh_ts != base_ts

    # Second write using old base_updated_at -> 409 code="stale"
    stale_edit = await client.patch(
        f"/api/v1/trips/{trip.id}/days/{day.id}",
        headers=headers,
        json={"base_updated_at": base_ts, "title": "Stale Update"},
    )
    assert stale_edit.status_code == 409
    assert stale_edit.json()["code"] == "stale"

    # Retrying with updated_at from first response succeeds
    second_edit = await client.patch(
        f"/api/v1/trips/{trip.id}/days/{day.id}",
        headers=headers,
        json={"base_updated_at": fresh_ts, "title": "Second Update"},
    )
    assert second_edit.status_code == 200
    assert second_edit.json()["days"][0]["title"] == "Second Update"
