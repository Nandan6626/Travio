from datetime import date, datetime, timedelta, timezone
import uuid
import pytest

from app.api.deps import get_today_date
from app.main import app
from app.models.profile import Profile
from app.models.trip import Trip, TripMember


@pytest.fixture
def fixed_today():
    day = date(2026, 12, 16)
    app.dependency_overrides[get_today_date] = lambda: day
    yield day
    app.dependency_overrides.pop(get_today_date, None)


async def test_trip_filters_tabs_search_counts_and_member_roles(
    client, make_token, db_session, fixed_today
):
    user_id = uuid.uuid4()
    other_id = uuid.uuid4()
    third_id = uuid.uuid4()

    db_session.add_all(
        [
            Profile(id=user_id, email="f1@travio.app"),
            Profile(id=other_id, email="f2@travio.app"),
            Profile(id=third_id, email="f3@travio.app"),
        ]
    )
    await db_session.flush()

    now = datetime.now(timezone.utc)
    # Ongoing: started 2026-12-15, num_days=3 -> ends 2026-12-17 (>= 2026-12-16)
    ongoing = Trip(
        owner_id=user_id,
        title="Goa Chill",
        destination_name="Goa",
        start_date=date(2026, 12, 15),
        num_days=3,
        travelers=2,
    )
    # Future near: starts 2026-12-21 -> days_until = 5 (shared as VIEWER, 2 members)
    future_near = Trip(
        owner_id=other_id,
        title="Jaipur Forts",
        destination_name="Jaipur",
        start_date=date(2026, 12, 21),
        num_days=2,
        travelers=4,
    )
    # Future far: starts 2027-01-10 -> days_until = 25 (with literal % in title)
    future_far = Trip(
        owner_id=user_id,
        title="100% Kerala Coast",
        destination_name="Varkala",
        start_date=date(2027, 1, 10),
        num_days=4,
        travelers=2,
    )
    # Past older: started 2026-10-01, num_days=2 -> ended 2026-10-02
    past_old = Trip(
        owner_id=user_id,
        title="Old Hampi",
        destination_name="Hampi",
        start_date=date(2026, 10, 1),
        num_days=2,
        travelers=2,
    )
    # Past newer: started 2026-12-01, num_days=3 -> ended 2026-12-03
    past_new = Trip(
        owner_id=user_id,
        title="Recent Goa",
        destination_name="Goa",
        start_date=date(2026, 12, 1),
        num_days=3,
        travelers=2,
    )
    # Undated trip
    undated = Trip(
        owner_id=user_id,
        title="Wishlist Mysuru",
        destination_name="Mysuru",
        start_date=None,
        num_days=2,
        travelers=2,
        updated_at=now - timedelta(hours=1),
    )
    # Another user's trip (user_id is NOT a member)
    stranger_trip = Trip(
        owner_id=third_id,
        title="Goa Secret Trip",
        destination_name="Goa",
        start_date=date(2026, 12, 25),
        num_days=2,
        travelers=2,
    )

    db_session.add_all(
        [ongoing, future_near, future_far, past_old, past_new, undated, stranger_trip]
    )
    await db_session.flush()

    db_session.add_all(
        [
            TripMember(trip_id=ongoing.id, user_id=user_id, role="OWNER"),
            TripMember(trip_id=future_near.id, user_id=other_id, role="OWNER"),
            TripMember(trip_id=future_near.id, user_id=user_id, role="VIEWER"),
            TripMember(trip_id=future_far.id, user_id=user_id, role="OWNER"),
            TripMember(trip_id=past_old.id, user_id=user_id, role="OWNER"),
            TripMember(trip_id=past_new.id, user_id=user_id, role="OWNER"),
            TripMember(trip_id=undated.id, user_id=user_id, role="OWNER"),
            TripMember(trip_id=stranger_trip.id, user_id=third_id, role="OWNER"),
        ]
    )
    await db_session.commit()

    headers = {"Authorization": f"Bearer {make_token(sub=str(user_id), email='f1@travio.app')}"}

    # Default when=upcoming -> ongoing + future_near + future_far soonest first
    up_resp = await client.get("/api/v1/trips", headers=headers)
    assert up_resp.status_code == 200
    up_data = up_resp.json()
    assert up_data["counts"] == {"upcoming": 3, "past": 2, "undated": 1}
    assert [t["title"] for t in up_data["items"]] == [
        "Goa Chill",
        "Jaipur Forts",
        "100% Kerala Coast",
    ]
    assert up_data["items"][0]["status"] == "ongoing"
    assert up_data["items"][0]["days_until"] is None
    assert up_data["items"][1]["status"] == "upcoming"
    assert up_data["items"][1]["days_until"] == 5
    assert up_data["items"][1]["my_role"] == "VIEWER"
    assert up_data["items"][1]["member_count"] == 2
    assert up_data["items"][2]["days_until"] == 25

    # when=past -> past_new then past_old (newest start_date first)
    past_resp = await client.get("/api/v1/trips?when=past", headers=headers)
    assert past_resp.status_code == 200
    assert [t["title"] for t in past_resp.json()["items"]] == ["Recent Goa", "Old Hampi"]
    assert all(t["status"] == "past" for t in past_resp.json()["items"])

    # when=undated -> undated only
    undated_resp = await client.get("/api/v1/trips?when=undated", headers=headers)
    assert undated_resp.status_code == 200
    assert [t["title"] for t in undated_resp.json()["items"]] == ["Wishlist Mysuru"]
    assert undated_resp.json()["items"][0]["status"] == "undated"

    # Search case-insensitively on destination + title across tabs (e.g. "GOA" in all)
    q_goa = await client.get("/api/v1/trips?when=all&q=GoA", headers=headers)
    assert q_goa.status_code == 200
    goa_titles = {t["title"] for t in q_goa.json()["items"]}
    assert goa_titles == {"Goa Chill", "Recent Goa"}
    assert "Goa Secret Trip" not in goa_titles

    # Search with "%" matches literally (only "100% Kerala Coast")
    q_pct = await client.get("/api/v1/trips?when=upcoming&q=%25", headers=headers)
    assert q_pct.status_code == 200
    assert [t["title"] for t in q_pct.json()["items"]] == ["100% Kerala Coast"]

    # Invalid when -> 422
    assert (await client.get("/api/v1/trips?when=invalid", headers=headers)).status_code == 422
