from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import uuid
from sqlalchemy import event

from app.api.deps import _share_limiter
from app.core.config import get_settings
from app.models.expense import TripExpense
from app.models.profile import Profile
from app.models.travel import TripFlight, TripStay
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.models.trip_invite import TripInvite
from app.models.trip_social import StopVote, TripComment
from app.services.invites import hash_token
from tests.conftest import test_engine

_FORBIDDEN_KEYS = {
    "id",
    "owner_id",
    "owner_name",
    "email",
    "notes",
    "flights",
    "stays",
    "expenses",
    "comments",
    "votes",
    "invites",
    "members",
    "source_session_id",
    "share_token",
    "budget_limit",
    "updated_at",
    "created_at",
    "cost_estimate",
    "cost_kind",
    "place_id",
}


def _assert_clean_public_payload(payload, private_strings: list[str]) -> None:
    if isinstance(payload, dict):
        for k, v in payload.items():
            assert k not in _FORBIDDEN_KEYS, f"Forbidden key {k!r} exposed in public payload"
            _assert_clean_public_payload(v, private_strings)
    elif isinstance(payload, list):
        for item in payload:
            _assert_clean_public_payload(item, private_strings)
    else:
        serialized = json.dumps(payload) if not isinstance(payload, str) else payload
        for secret in private_strings:
            assert secret.lower() not in serialized.lower(), (
                f"Private string {secret!r} leaked in public payload"
            )


async def _seed_rich_shared_trip(db_session):
    owner_id = uuid.uuid4()
    friend_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="asha.private@travio.app", display_name="Asha OwnerSecret"),
            Profile(id=friend_id, email="ravi.private@travio.app", display_name="Ravi FriendSecret"),
        ]
    )
    await db_session.flush()

    token = "PublicShareToken_0123456789_abcd"
    trip = Trip(
        owner_id=owner_id,
        title="Royal Mysuru Tour",
        destination_name="Mysuru",
        destination_lat=12.2958,
        destination_lon=76.6394,
        start_date=date(2027, 2, 10),
        num_days=1,
        travelers=2,
        currency="INR",
        budget_limit=Decimal("77777.00"),
        budget={
            "total_estimate": 12400.0,
            "per_person": 6200.0,
            "breakdown": {"stay": 7000.0, "food": 3000.0, "activities": 2400.0},
            "note": "Estimated per person and stay costs.",
        },
        share_token=token,
        share_enabled_at=datetime.now(timezone.utc),
        share_show_budget=True,
    )
    db_session.add(trip)
    await db_session.flush()

    day1 = TripDay(
        trip_id=trip.id,
        day_number=1,
        date=date(2027, 2, 10),
        title="Palaces & Markets",
        summary="Historic highlights",
        weather={"summary": "Sunny", "temp_min_c": 18, "temp_max_c": 29, "rain_chance_pct": 10},
        route={
            "source": "osrm",
            "distance_km": 6.4,
            "duration_min": 18,
            "coordinates": [[76.655, 12.305], [76.652, 12.313]],
        },
    )
    db_session.add(day1)
    await db_session.flush()

    item1 = TripItem(
        day_id=day1.id,
        position=1,
        name="Mysuru Palace",
        category="sights",
        lat=12.305,
        lon=76.655,
        start_time="09:00",
        duration_min=90,
        travel_from_prev_min=None,
        cost_estimate=100.0,
        cost_kind="verified",
        notes="SECRET_STOP_NOTE_9999",
        place_id="geoapify_secret_place_1",
    )
    item2 = TripItem(
        day_id=day1.id,
        position=2,
        name="Devaraja Market",
        category="shopping",
        lat=12.313,
        lon=76.652,
        start_time="11:00",
        duration_min=60,
        travel_from_prev_min=15,
    )
    db_session.add_all([item1, item2])
    await db_session.flush()

    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=friend_id, role="EDITOR"),
            TripInvite(
                trip_id=trip.id,
                created_by=owner_id,
                role="EDITOR",
                token_hash=hash_token("SecretInviteToken_9876543210_xyz"),
                expires_at=datetime.now(timezone.utc) + timedelta(days=3),
                max_uses=2,
            ),
            TripFlight(
                trip_id=trip.id,
                offer_id="off_secret_flight_id",
                live_mode=False,
                owner_name="IndiGo SECRET_AIRLINE",
                total_amount="5400.00",
                total_currency="INR",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=3),
                snapshot_json={"slices": []},
            ),
            TripStay(
                trip_id=trip.id,
                name="Taj SECRET_HOTEL",
                check_in=date(2027, 2, 10),
                check_out=date(2027, 2, 11),
                price_total=9500.0,
                currency="INR",
                notes="Hotel confirmation SECRET_CONF",
            ),
            TripExpense(
                trip_id=trip.id,
                day_id=day1.id,
                item_id=item1.id,
                category="other",
                title="SECRET_EXPENSE_TITLE",
                amount=Decimal("900.00"),
                currency="INR",
                created_by=owner_id,
            ),
            TripComment(
                trip_id=trip.id,
                day_id=day1.id,
                author_id=friend_id,
                body="SECRET_COMMENT_GOSSIP",
            ),
            StopVote(trip_id=trip.id, item_id=item1.id, user_id=owner_id),
        ]
    )
    await db_session.commit()
    return trip.id, token


async def test_public_share_returns_only_safe_allowlisted_fields_and_headers(client, db_session):
    _share_limiter._buckets.clear()
    _trip_id, token = await _seed_rich_shared_trip(db_session)

    # No Authorization header at all
    resp = await client.get(f"/api/v1/share/{token}")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store"
    assert resp.headers.get("x-robots-tag") == "noindex"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    data = resp.json()
    assert data["title"] == "Royal Mysuru Tour"
    assert data["destination_name"] == "Mysuru"
    assert data["num_days"] == 1
    assert data["travelers"] == 2
    assert data["start_date"] == "2027-02-10"
    assert data["end_date"] == "2027-02-10"
    assert data["budget"]["total_estimate"] == 12400.0
    assert data["budget"]["per_person"] == 6200.0
    assert len(data["days"]) == 1
    assert data["days"][0]["route"]["source"] == "osrm"
    assert [s["name"] for s in data["days"][0]["stops"]] == ["Mysuru Palace", "Devaraja Market"]

    _assert_clean_public_payload(
        data,
        [
            "asha.private@travio.app",
            "ravi.private@travio.app",
            "OwnerSecret",
            "FriendSecret",
            "SECRET_STOP_NOTE_9999",
            "SECRET_AIRLINE",
            "SECRET_HOTEL",
            "SECRET_CONF",
            "SECRET_EXPENSE_TITLE",
            "SECRET_COMMENT_GOSSIP",
            token,
        ],
    )


async def test_public_share_hides_budget_when_disabled(client, db_session):
    _share_limiter._buckets.clear()
    trip_id, token = await _seed_rich_shared_trip(db_session)
    trip = await db_session.get(Trip, trip_id)
    trip.share_show_budget = False
    await db_session.commit()

    resp = await client.get(f"/api/v1/share/{token}")
    assert resp.status_code == 200
    assert resp.json()["budget"] is None


async def test_public_share_malformed_tokens_skip_db_and_return_404_headers(client):
    _share_limiter._buckets.clear()
    sql_count = 0

    def _count_sql(*_args):
        nonlocal sql_count
        sql_count += 1

    event.listen(test_engine.sync_engine, "before_cursor_execute", _count_sql)
    try:
        for bad in ("abc", "too_short_token", "bad!char_token_0123456789", "x" * 80):
            resp = await client.get(f"/api/v1/share/{bad}")
            assert resp.status_code == 404
            assert resp.json()["code"] == "share_not_found"
            assert resp.headers.get("cache-control") == "no-store"
            assert resp.headers.get("x-robots-tag") == "noindex"
    finally:
        event.remove(test_engine.sync_engine, "before_cursor_execute", _count_sql)

    assert sql_count == 0

    # Unknown valid-format token hits DB once and still returns 404 + no-store/noindex headers
    unknown = await client.get("/api/v1/share/UnknownValidFormatToken_0123456789")
    assert unknown.status_code == 404
    assert unknown.json()["code"] == "share_not_found"
    assert unknown.headers.get("cache-control") == "no-store"
    assert unknown.headers.get("x-robots-tag") == "noindex"


async def test_public_share_rate_limit(client, db_session, monkeypatch):
    _share_limiter._buckets.clear()
    monkeypatch.setenv("SHARE_RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()

    _trip_id, token = await _seed_rich_shared_trip(db_session)
    for _ in range(3):
        assert (await client.get(f"/api/v1/share/{token}")).status_code == 200

    blocked = await client.get(f"/api/v1/share/{token}")
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "rate_limited"
    assert blocked.headers.get("cache-control") == "no-store"
    _share_limiter._buckets.clear()
