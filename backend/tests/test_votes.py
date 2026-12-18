import asyncio
import uuid
import pytest

from app.api.deps import _comment_limiter, _vote_limiter
from app.core.config import get_settings
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember


def _headers(make_token, user_id: uuid.UUID, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(user_id), email=email)}"}


async def _seed_vote_trip(db_session):
    owner_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="vo@travio.app", display_name="Asha"),
            Profile(id=viewer_id, email="vv@travio.app", display_name="Ravi"),
            Profile(id=stranger_id, email="vs@travio.app", display_name="Stranger"),
        ]
    )
    await db_session.flush()
    trip = Trip(
        owner_id=owner_id,
        title="Goa Votes",
        destination_name="Goa",
        num_days=2,
        travelers=2,
    )
    db_session.add(trip)
    await db_session.flush()
    day1 = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    day2 = TripDay(trip_id=trip.id, day_number=2, title="Day 2")
    db_session.add_all([day1, day2])
    await db_session.flush()
    item1 = TripItem(
        day_id=day1.id,
        position=1,
        name="Chapora Fort",
        category="sights",
        lat=15.606,
        lon=73.736,
    )
    item2 = TripItem(
        day_id=day2.id,
        position=1,
        name="Baga Beach",
        category="nature",
        lat=15.555,
        lon=73.751,
    )
    db_session.add_all([item1, item2])
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    return trip.id, day1.id, day2.id, item1.id, item2.id, trip.updated_at, owner_id, viewer_id, stranger_id


async def test_votes_put_delete_idempotency_and_stranger_404(client, make_token, db_session):
    _vote_limiter._buckets.clear()
    trip_id, _d1, _d2, item1_id, _i2, _u, owner_id, viewer_id, stranger_id = await _seed_vote_trip(
        db_session
    )
    owner_h = _headers(make_token, owner_id, "vo@travio.app")
    viewer_h = _headers(make_token, viewer_id, "vv@travio.app")
    stranger_h = _headers(make_token, stranger_id, "vs@travio.app")

    assert (await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=stranger_h)).status_code == 404

    other_trip = Trip(owner_id=owner_id, title="Other", num_days=1, travelers=1)
    db_session.add(other_trip)
    await db_session.flush()
    other_day = TripDay(trip_id=other_trip.id, day_number=1, title="D1")
    db_session.add(other_day)
    await db_session.flush()
    other_item = TripItem(day_id=other_day.id, position=1, name="X", category="sights", lat=15.0, lon=73.0)
    db_session.add(other_item)
    await db_session.commit()
    assert (
        await client.put(f"/api/v1/trips/{trip_id}/items/{other_item.id}/vote", headers=owner_h)
    ).status_code == 404

    v1 = (await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)).json()
    assert v1 == {"item_id": str(item1_id), "count": 1, "mine": True, "voters": ["Ravi"]}
    v1_dup = (await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)).json()
    assert v1_dup["count"] == 1

    v2 = (await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=owner_h)).json()
    assert v2["count"] == 2
    assert set(v2["voters"]) == {"Asha", "Ravi"}

    unv_owner = (await client.delete(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=owner_h)).json()
    assert unv_owner == {"item_id": str(item1_id), "count": 1, "mine": False, "voters": ["Ravi"]}
    unv_again = await client.delete(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=owner_h)
    assert unv_again.status_code == 200
    assert unv_again.json()["count"] == 1


async def test_social_summary_counts_mine_and_latest_activity(client, make_token, db_session):
    _vote_limiter._buckets.clear()
    _comment_limiter._buckets.clear()
    trip_id, day1_id, _d2, item1_id, item2_id, _u, owner_id, viewer_id, _s = await _seed_vote_trip(
        db_session
    )
    owner_h = _headers(make_token, owner_id, "vo@travio.app")
    viewer_h = _headers(make_token, viewer_id, "vv@travio.app")

    # Initial vote by viewer
    await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)

    # One kept comment + one soft-deleted comment
    await client.post(
        f"/api/v1/trips/{trip_id}/comments",
        headers=owner_h,
        json={"day_id": str(day1_id), "body": "Active comment"},
    )
    c_del = (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            json={"day_id": str(day1_id), "body": "Will be deleted"},
        )
    ).json()
    await client.delete(f"/api/v1/trips/{trip_id}/comments/{c_del['id']}", headers=owner_h)

    sum_owner = (await client.get(f"/api/v1/trips/{trip_id}/social", headers=owner_h)).json()
    assert sum_owner["comment_counts"][str(day1_id)] == 1
    assert sum_owner["votes"][str(item1_id)]["count"] == 1
    assert sum_owner["votes"][str(item1_id)]["mine"] is False
    t_initial = sum_owner["latest_activity_at"]
    assert t_initial is not None

    sum_viewer = (await client.get(f"/api/v1/trips/{trip_id}/social", headers=viewer_h)).json()
    assert sum_viewer["votes"][str(item1_id)]["mine"] is True

    # Posting a comment advances latest_activity_at
    await asyncio.sleep(0.015)
    await client.post(
        f"/api/v1/trips/{trip_id}/comments",
        headers=viewer_h,
        json={"day_id": str(day1_id), "body": "New reply"},
    )
    sum_after_comment = (await client.get(f"/api/v1/trips/{trip_id}/social", headers=viewer_h)).json()
    assert sum_after_comment["comment_counts"][str(day1_id)] == 2
    assert sum_after_comment["latest_activity_at"] > t_initial

    # Casting a vote on another stop advances latest_activity_at further
    await asyncio.sleep(0.015)
    await client.put(f"/api/v1/trips/{trip_id}/items/{item2_id}/vote", headers=owner_h)
    sum_after_vote = (await client.get(f"/api/v1/trips/{trip_id}/social", headers=owner_h)).json()
    assert sum_after_vote["votes"][str(item2_id)]["count"] == 1
    assert sum_after_vote["latest_activity_at"] > sum_after_comment["latest_activity_at"]


async def test_move_stop_preserves_votes(client, make_token, db_session):
    _vote_limiter._buckets.clear()
    trip_id, _d1, day2_id, item1_id, item2_id, _u, owner_id, viewer_id, _s = await _seed_vote_trip(
        db_session
    )
    owner_h = _headers(make_token, owner_id, "vo@travio.app")
    viewer_h = _headers(make_token, viewer_id, "vv@travio.app")

    await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=viewer_h)

    fresh_trip = await db_session.get(Trip, trip_id)
    await db_session.refresh(fresh_trip)

    move_resp = await client.put(
        f"/api/v1/trips/{trip_id}/days/{day2_id}/order",
        headers=owner_h,
        json={"base_updated_at": fresh_trip.updated_at.isoformat(), "item_ids": [str(item2_id), str(item1_id)]},
    )
    assert move_resp.status_code == 200

    after_move = (await client.get(f"/api/v1/trips/{trip_id}/social", headers=viewer_h)).json()
    assert after_move["votes"][str(item1_id)]["count"] == 1
    assert after_move["votes"][str(item1_id)]["mine"] is True


async def test_votes_rate_limit(client, make_token, db_session, monkeypatch):
    _vote_limiter._buckets.clear()
    monkeypatch.setenv("VOTES_PER_MINUTE", "3")
    get_settings.cache_clear()
    trip_id, _d1, _d2, item1_id, *_rest = await _seed_vote_trip(db_session)
    trip_obj = await db_session.get(Trip, trip_id)
    owner_h = _headers(make_token, trip_obj.owner_id, "vo@travio.app")

    for _ in range(3):
        assert (
            await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=owner_h)
        ).status_code == 200

    blocked = await client.put(f"/api/v1/trips/{trip_id}/items/{item1_id}/vote", headers=owner_h)
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limited"
    _vote_limiter._buckets.clear()
