from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid
import pytest
from sqlalchemy import func, select

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.main import app
from app.models.expense import TripExpense
from app.models.profile import Profile
from app.models.travel import TripFlight, TripStay
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.models.trip_invite import TripInvite
from app.models.trip_social import StopVote, TripComment
from app.services.invites import hash_token
from app.services.planning.factory import get_planner
from app.services.planning.runner import PlanRunner
from tests.conftest import TestSessionLocal


def _headers(make_token, user_id: uuid.UUID, email: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(user_id), email=email)}"}


@pytest.fixture
def fast_runner(monkeypatch):
    monkeypatch.setenv("FAKE_PLANNER_STEP_DELAY_SECONDS", "0")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    runner = PlanRunner(TestSessionLocal, get_planner, get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: runner
    yield runner
    _plan_generate_limiter._buckets.clear()
    app.dependency_overrides.pop(get_plan_runner, None)


async def test_cascade_delete_trip_removes_all_related_rows(client, make_token, db_session):
    owner_id = uuid.uuid4()
    member_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="casco@travio.app", display_name="Asha"),
            Profile(id=member_id, email="cascm@travio.app", display_name="Ravi"),
        ]
    )
    await db_session.flush()

    trip = Trip(
        owner_id=owner_id,
        title="Full Trip Cascade",
        destination_name="Mysuru",
        num_days=1,
        travelers=2,
    )
    db_session.add(trip)
    await db_session.flush()

    day = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    db_session.add(day)
    await db_session.flush()

    item = TripItem(
        day_id=day.id,
        position=1,
        name="Palace",
        category="sights",
        lat=12.305,
        lon=76.655,
    )
    db_session.add(item)
    await db_session.flush()

    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=member_id, role="VIEWER"),
            TripInvite(
                trip_id=trip.id,
                created_by=owner_id,
                role="VIEWER",
                token_hash=hash_token("CascadeToken_0123456789_abcdefg"),
                expires_at=datetime.now(timezone.utc) + timedelta(days=5),
                max_uses=5,
            ),
            TripComment(trip_id=trip.id, day_id=day.id, author_id=owner_id, body="Day note"),
            TripComment(trip_id=trip.id, day_id=None, author_id=member_id, body="General chat"),
            StopVote(trip_id=trip.id, item_id=item.id, user_id=member_id),
            TripFlight(
                trip_id=trip.id,
                offer_id="off_cascade_1",
                live_mode=False,
                owner_name="IndiGo",
                total_amount="4500.00",
                total_currency="INR",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
                snapshot_json={"slices": []},
            ),
            TripStay(
                trip_id=trip.id,
                name="Royal Inn",
                check_in=date(2026, 12, 20),
                check_out=date(2026, 12, 22),
                price_total=6000.0,
                currency="INR",
            ),
            TripExpense(
                trip_id=trip.id,
                day_id=day.id,
                item_id=item.id,
                category="activities",
                title="Tickets",
                amount=Decimal("200.00"),
                currency="INR",
                created_by=owner_id,
            ),
        ]
    )
    await db_session.commit()
    trip_id, day_id, item_id = trip.id, day.id, item.id

    owner_h = _headers(make_token, owner_id, "casco@travio.app")
    resp = await client.delete(f"/api/v1/trips/{trip_id}", headers=owner_h)
    assert resp.status_code == 204

    assert (await db_session.scalar(select(func.count()).select_from(TripDay).where(TripDay.trip_id == trip_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripItem).where(TripItem.day_id == day_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripMember).where(TripMember.trip_id == trip_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripInvite).where(TripInvite.trip_id == trip_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripComment).where(TripComment.trip_id == trip_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(StopVote).where(StopVote.item_id == item_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripFlight).where(TripFlight.trip_id == trip_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripStay).where(TripStay.trip_id == trip_id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripExpense).where(TripExpense.trip_id == trip_id))) == 0


async def test_cascade_replace_days_removes_social_on_replaced_days_keeps_general_chat(
    client, make_token, db_session, fast_runner
):
    owner_h = {"Authorization": f"Bearer {make_token(email='replacecas@travio.app')}"}

    gen1 = await client.post("/api/v1/plan/generate", headers=owner_h, json={"prompt": "2 days in Mysuru"})
    assert gen1.status_code == 202
    s1_id = gen1.json()["session_id"]
    await fast_runner.wait_idle()

    apply1 = await client.post(
        f"/api/v1/plan/sessions/{s1_id}/apply",
        headers=owner_h,
        json={"target": "new", "new_trip": {"title": "Mysuru Replace"}},
    )
    assert apply1.status_code == 200
    trip_id = uuid.UUID(apply1.json()["trip_id"])

    trip_detail = (await client.get(f"/api/v1/trips/{trip_id}", headers=owner_h)).json()
    old_day1_id = uuid.UUID(trip_detail["days"][0]["id"])
    old_item1_id = uuid.UUID(trip_detail["days"][0]["items"][0]["id"])

    # Add a vote on day 1's item, a comment on day 1, and a general Trip chat comment
    assert (await client.put(f"/api/v1/trips/{trip_id}/items/{old_item1_id}/vote", headers=owner_h)).status_code == 200
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            json={"day_id": str(old_day1_id), "body": "Day 1 chatter"},
        )
    ).status_code == 201
    assert (
        await client.post(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            json={"day_id": None, "body": "General trip chat"},
        )
    ).status_code == 201

    # Generate a second plan and replace conflicting days in the existing trip
    gen2 = await client.post("/api/v1/plan/generate", headers=owner_h, json={"prompt": "2 days in Mysuru"})
    assert gen2.status_code == 202
    s2_id = gen2.json()["session_id"]
    await fast_runner.wait_idle()

    apply2 = await client.post(
        f"/api/v1/plan/sessions/{s2_id}/apply",
        headers=owner_h,
        json={
            "target": "existing",
            "trip_id": str(trip_id),
            "on_conflict": "replace_days",
        },
    )
    assert apply2.status_code == 200

    # Replaced day's comments and votes must be cascaded away
    assert (
        await db_session.scalar(
            select(func.count()).select_from(TripComment).where(TripComment.day_id == old_day1_id)
        )
    ) == 0
    assert (
        await db_session.scalar(
            select(func.count()).select_from(StopVote).where(StopVote.item_id == old_item1_id)
        )
    ) == 0

    # General trip chat stays untouched
    gen_comments = (
        await client.get(
            f"/api/v1/trips/{trip_id}/comments",
            headers=owner_h,
            params={"day_id": "general"},
        )
    ).json()["items"]
    assert [c["body"] for c in gen_comments] == ["General trip chat"]


async def test_cascade_delete_day_and_item_removes_comments_and_votes(
    client, make_token, db_session
):
    owner_id = uuid.uuid4()
    db_session.add(Profile(id=owner_id, email="di@travio.app", display_name="Asha"))
    await db_session.flush()

    trip = Trip(owner_id=owner_id, title="Day Item Cascade", num_days=2, travelers=2)
    db_session.add(trip)
    await db_session.flush()

    day1 = TripDay(trip_id=trip.id, day_number=1, title="Day 1")
    day2 = TripDay(trip_id=trip.id, day_number=2, title="Day 2")
    db_session.add_all([day1, day2])
    await db_session.flush()

    item1 = TripItem(day_id=day1.id, position=1, name="Spot 1", category="sights", lat=12.3, lon=76.6)
    item2 = TripItem(day_id=day2.id, position=1, name="Spot 2", category="food", lat=12.31, lon=76.61)
    db_session.add_all([item1, item2])
    await db_session.flush()

    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripComment(trip_id=trip.id, day_id=day1.id, author_id=owner_id, body="Keep D1"),
            TripComment(trip_id=trip.id, day_id=day2.id, author_id=owner_id, body="Drop D2"),
            TripComment(trip_id=trip.id, day_id=None, author_id=owner_id, body="Keep General"),
            StopVote(trip_id=trip.id, item_id=item1.id, user_id=owner_id),
            StopVote(trip_id=trip.id, item_id=item2.id, user_id=owner_id),
        ]
    )
    await db_session.commit()
    owner_h = _headers(make_token, owner_id, "di@travio.app")

    # Delete item1 -> removes item1's votes, keeps item2's votes
    del_item = await client.delete(
        f"/api/v1/trips/{trip.id}/items/{item1.id}",
        headers=owner_h,
        params={"base_updated_at": trip.updated_at.isoformat()},
    )
    assert del_item.status_code == 200
    assert (await db_session.scalar(select(func.count()).select_from(StopVote).where(StopVote.item_id == item1.id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(StopVote).where(StopVote.item_id == item2.id))) == 1

    # Delete day2 -> removes day2's comments and item2's votes, keeps day1 & general comments
    del_day = await client.delete(
        f"/api/v1/trips/{trip.id}/days/{day2.id}",
        headers=owner_h,
        params={"base_updated_at": del_item.json()["updated_at"]},
    )
    assert del_day.status_code == 200
    assert (await db_session.scalar(select(func.count()).select_from(TripComment).where(TripComment.day_id == day2.id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(StopVote).where(StopVote.item_id == item2.id))) == 0
    assert (await db_session.scalar(select(func.count()).select_from(TripComment).where(TripComment.day_id == day1.id))) == 1
    assert (await db_session.scalar(select(func.count()).select_from(TripComment).where(TripComment.day_id.is_(None)))) == 1
