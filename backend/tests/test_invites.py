import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import _invite_limiter
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.base import Base
from app.models.profile import Profile
from app.models.trip import Trip, TripMember
from app.models.trip_invite import TripInvite
from app.services.invites import accept_invite, hash_token
from tests.conftest import enable_sqlite_foreign_keys


def _headers(make_token, user_id: str | uuid.UUID, email: str = "u@travio.app") -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(user_id), email=email)}"}


async def _seed_trip(db_session, *, owner_name: str | None = "Asha"):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="owner@travio.app", display_name=owner_name),
            Profile(id=editor_id, email="editor@travio.app", display_name="Vikram"),
            Profile(id=viewer_id, email="viewer@travio.app", display_name="Meera"),
            Profile(id=stranger_id, email="stranger@travio.app", display_name="Rohan"),
        ]
    )
    await db_session.flush()
    trip = Trip(
        owner_id=owner_id,
        title="Goa with friends",
        destination_name="Goa",
        num_days=3,
        travelers=4,
    )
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
    return trip.id, owner_id, editor_id, viewer_id, stranger_id


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("POST", f"/api/v1/trips/{uuid.uuid4()}/invites", {"role": "EDITOR"}),
        ("GET", f"/api/v1/trips/{uuid.uuid4()}/invites", None),
        ("DELETE", f"/api/v1/trips/{uuid.uuid4()}/invites/{uuid.uuid4()}", None),
        ("POST", "/api/v1/invites/preview", {"token": "a" * 32}),
        ("POST", "/api/v1/invites/accept", {"token": "a" * 32}),
    ],
)
async def test_invite_routes_require_auth(client, method, path, body):
    resp = await client.request(method, path, json=body)
    assert resp.status_code == 401


async def test_create_list_revoke_and_hash_only_storage(client, make_token, db_session):
    trip_id, owner_id, editor_id, viewer_id, stranger_id = await _seed_trip(db_session)
    owner_h = _headers(make_token, owner_id, "owner@travio.app")
    editor_h = _headers(make_token, editor_id, "editor@travio.app")
    viewer_h = _headers(make_token, viewer_id, "viewer@travio.app")
    stranger_h = _headers(make_token, stranger_id, "stranger@travio.app")

    # Non-owners get 403, stranger gets 404
    assert (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=editor_h, json={"role": "EDITOR"})
    ).status_code == 403
    assert (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=viewer_h, json={"role": "VIEWER"})
    ).status_code == 403
    assert (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=stranger_h, json={"role": "EDITOR"})
    ).status_code == 404

    # Validation 422s
    assert (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=owner_h, json={"role": "OWNER"})
    ).status_code == 422
    assert (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=owner_h, json={"expires_in_days": 2})
    ).status_code == 422
    assert (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=owner_h, json={"max_uses": 0})
    ).status_code == 422
    assert (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=owner_h, json={"max_uses": 51})
    ).status_code == 422

    created_resp = await client.post(
        f"/api/v1/trips/{trip_id}/invites",
        headers=owner_h,
        json={"role": "EDITOR", "expires_in_days": 7, "max_uses": 5},
    )
    assert created_resp.status_code == 201
    created = created_resp.json()
    raw_token = created["token"]
    assert len(raw_token) >= 20
    assert created["url_path"] == f"/invite/{raw_token}"

    # Verify DB stores ONLY sha256 hex digest and never raw_token in any column
    row = (
        await db_session.execute(select(TripInvite).where(TripInvite.id == uuid.UUID(created["id"])))
    ).scalar_one()
    assert row.token_hash == hash_token(raw_token)
    for col in TripInvite.__table__.columns:
        assert str(getattr(row, col.name)) != raw_token

    # List returns no token fields
    listed = (await client.get(f"/api/v1/trips/{trip_id}/invites", headers=owner_h)).json()["items"]
    assert len(listed) == 1
    assert "token" not in listed[0]
    assert "token_hash" not in listed[0]
    assert listed[0]["status"] == "active"

    # Revoking invite of another trip -> 404
    other_trip = Trip(owner_id=owner_id, title="Other", num_days=1, travelers=1)
    db_session.add(other_trip)
    await db_session.flush()
    db_session.add(TripMember(trip_id=other_trip.id, user_id=owner_id, role="OWNER"))
    await db_session.commit()
    assert (
        await client.delete(f"/api/v1/trips/{other_trip.id}/invites/{row.id}", headers=owner_h)
    ).status_code == 404

    # Revoke succeeds cleanly & is idempotent
    assert (
        await client.delete(f"/api/v1/trips/{trip_id}/invites/{row.id}", headers=owner_h)
    ).status_code == 204
    assert (
        await client.delete(f"/api/v1/trips/{trip_id}/invites/{row.id}", headers=owner_h)
    ).status_code == 204


async def test_invite_active_limit_20_blocks_21st(client, make_token, db_session):
    trip_id, owner_id, *_ = await _seed_trip(db_session)
    owner_h = _headers(make_token, owner_id, "owner@travio.app")

    for _ in range(20):
        resp = await client.post(
            f"/api/v1/trips/{trip_id}/invites",
            headers=owner_h,
            json={"role": "VIEWER"},
        )
        assert resp.status_code == 201

    resp_21 = await client.post(
        f"/api/v1/trips/{trip_id}/invites",
        headers=owner_h,
        json={"role": "VIEWER"},
    )
    assert resp_21.status_code == 409
    assert resp_21.json()["code"] == "too_many_invites"


async def test_invite_preview_accept_idempotency_and_failure_codes(client, make_token, db_session):
    _invite_limiter._buckets.clear()
    trip_id, owner_id, editor_id, viewer_id, stranger_id = await _seed_trip(
        db_session, owner_name=""
    )
    owner_h = _headers(make_token, owner_id, "owner@travio.app")
    editor_h = _headers(make_token, editor_id, "editor@travio.app")
    viewer_h = _headers(make_token, viewer_id, "viewer@travio.app")
    friend_h = _headers(make_token, stranger_id, "stranger@travio.app")

    inv_editor = (
        await client.post(
            f"/api/v1/trips/{trip_id}/invites",
            headers=owner_h,
            json={"role": "EDITOR", "expires_in_days": 7, "max_uses": 5},
        )
    ).json()
    tok_editor = inv_editor["token"]

    # Preview for non-member hides trip_id and email, falls back empty display_name -> "Travio traveller"
    preview_resp = await client.post(
        "/api/v1/invites/preview",
        headers=friend_h,
        json={"token": tok_editor},
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()
    assert preview["trip_id"] is None
    assert preview["trip_title"] == "Goa with friends"
    assert preview["role"] == "EDITOR"
    assert preview["invited_by"] == "Travio traveller"
    assert preview["already_member"] is False
    assert "owner@travio.app" not in preview_resp.text

    # Accept -> 201, use_count=1
    accept1 = await client.post(
        "/api/v1/invites/accept",
        headers=friend_h,
        json={"token": tok_editor},
    )
    assert accept1.status_code == 201
    assert accept1.json() == {"trip_id": str(trip_id), "role": "EDITOR", "already_member": False}

    # Accept again -> 200 already_member and use_count still 1
    accept2 = await client.post(
        "/api/v1/invites/accept",
        headers=friend_h,
        json={"token": tok_editor},
    )
    assert accept2.status_code == 200
    assert accept2.json() == {"trip_id": str(trip_id), "role": "EDITOR", "already_member": True}
    inv_row = await db_session.get(TripInvite, uuid.UUID(inv_editor["id"]))
    await db_session.refresh(inv_row)
    assert inv_row.use_count == 1

    # Owner accepting own link -> 200 already_member OWNER, use_count unchanged
    owner_acc = await client.post(
        "/api/v1/invites/accept",
        headers=owner_h,
        json={"token": tok_editor},
    )
    assert owner_acc.status_code == 200
    assert owner_acc.json()["role"] == "OWNER"
    assert owner_acc.json()["already_member"] is True
    await db_session.refresh(inv_row)
    assert inv_row.use_count == 1

    # Existing VIEWER accepting EDITOR link stays VIEWER (no privilege escalation)
    viewer_acc = await client.post(
        "/api/v1/invites/accept",
        headers=viewer_h,
        json={"token": tok_editor},
    )
    assert viewer_acc.status_code == 200
    assert viewer_acc.json()["role"] == "VIEWER"
    assert viewer_acc.json()["already_member"] is True
    await db_session.refresh(inv_row)
    assert inv_row.use_count == 1

    # Max uses = 1 link: C joins, D gets 410 invite_used_up; existing EDITOR stays EDITOR
    inv_one = (
        await client.post(
            f"/api/v1/trips/{trip_id}/invites",
            headers=owner_h,
            json={"role": "VIEWER", "max_uses": 1},
        )
    ).json()
    tok_one = inv_one["token"]

    # Existing EDITOR accepting VIEWER link keeps EDITOR role and doesn't consume use
    ed_acc = await client.post(
        "/api/v1/invites/accept",
        headers=editor_h,
        json={"token": tok_one},
    )
    assert ed_acc.status_code == 200
    assert ed_acc.json()["role"] == "EDITOR"

    c_h = _headers(make_token, uuid.uuid4(), "c@travio.app")
    d_h = _headers(make_token, uuid.uuid4(), "d@travio.app")
    assert (await client.post("/api/v1/invites/accept", headers=c_h, json={"token": tok_one})).status_code == 201
    used_up_resp = await client.post("/api/v1/invites/accept", headers=d_h, json={"token": tok_one})
    assert used_up_resp.status_code == 410
    assert used_up_resp.json()["code"] == "invite_used_up"

    # Revoked -> 410 invite_revoked
    inv_rev = (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=owner_h, json={"role": "VIEWER"})
    ).json()
    await client.delete(f"/api/v1/trips/{trip_id}/invites/{inv_rev['id']}", headers=owner_h)
    rev_resp = await client.post("/api/v1/invites/preview", headers=d_h, json={"token": inv_rev["token"]})
    assert rev_resp.status_code == 410
    assert rev_resp.json()["code"] == "invite_revoked"

    # Expired -> 410 invite_expired
    inv_exp = (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=owner_h, json={"role": "VIEWER"})
    ).json()
    exp_row = await db_session.get(TripInvite, uuid.UUID(inv_exp["id"]))
    exp_row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    await db_session.commit()
    exp_resp = await client.post("/api/v1/invites/accept", headers=d_h, json={"token": inv_exp["token"]})
    assert exp_resp.status_code == 410
    assert exp_resp.json()["code"] == "invite_expired"

    # Unknown valid-format token and malformed tokens -> 404 invite_not_found
    unk_resp = await client.post("/api/v1/invites/preview", headers=d_h, json={"token": "Z" * 35})
    assert unk_resp.status_code == 404
    assert unk_resp.json()["code"] == "invite_not_found"

    for bad_token in ("abc", "a" * 200, "../" + "a" * 30):
        malformed_resp = await client.post(
            "/api/v1/invites/accept", headers=d_h, json={"token": bad_token}
        )
        assert malformed_resp.status_code == 404
        assert malformed_resp.json()["code"] == "invite_not_found"


async def test_invite_preview_and_accept_rate_limit(client, make_token, db_session, monkeypatch):
    _invite_limiter._buckets.clear()
    monkeypatch.setenv("INVITE_RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()
    trip_id, owner_id, *_ = await _seed_trip(db_session)
    owner_h = _headers(make_token, owner_id, "owner@travio.app")
    user_preview_h = _headers(make_token, uuid.uuid4(), "rlp@travio.app")
    user_accept_h = _headers(make_token, uuid.uuid4(), "rla@travio.app")

    tok = (
        await client.post(f"/api/v1/trips/{trip_id}/invites", headers=owner_h, json={"role": "VIEWER"})
    ).json()["token"]

    for _ in range(3):
        assert (await client.post("/api/v1/invites/preview", headers=user_preview_h, json={"token": tok})).status_code == 200

    blocked_preview = await client.post("/api/v1/invites/preview", headers=user_preview_h, json={"token": tok})
    assert blocked_preview.status_code == 429
    assert blocked_preview.json()["code"] == "rate_limited"

    for _ in range(3):
        assert (await client.post("/api/v1/invites/preview", headers=user_accept_h, json={"token": tok})).status_code == 200
    blocked_accept = await client.post("/api/v1/invites/accept", headers=user_accept_h, json={"token": tok})
    assert blocked_accept.status_code == 429
    assert blocked_accept.json()["code"] == "rate_limited"
    _invite_limiter._buckets.clear()


async def test_invite_concurrent_last_seat_atomic(tmp_path):
    db_file = tmp_path / "invite_race.db"
    race_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    enable_sqlite_foreign_keys(race_engine)
    async with race_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    RaceSession = async_sessionmaker(race_engine, expire_on_commit=False, class_=AsyncSession)

    owner_id, u1, u2 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    raw_token = "RaceToken_0123456789_abcdefghijk"
    async with RaceSession() as setup_db:
        setup_db.add_all(
            [
                Profile(id=owner_id, email="ro@travio.app", display_name="Owner"),
                Profile(id=u1, email="c1@travio.app", display_name="C1"),
                Profile(id=u2, email="c2@travio.app", display_name="C2"),
            ]
        )
        await setup_db.flush()
        trip = Trip(owner_id=owner_id, title="Race Trip", num_days=1, travelers=2)
        setup_db.add(trip)
        await setup_db.flush()
        setup_db.add(TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"))
        setup_db.add(
            TripInvite(
                trip_id=trip.id,
                created_by=owner_id,
                role="EDITOR",
                token_hash=hash_token(raw_token),
                expires_at=datetime.now(timezone.utc) + timedelta(days=5),
                max_uses=1,
            )
        )
        await setup_db.commit()
        trip_id = trip.id

    async def _try_accept(uid: uuid.UUID):
        async with RaceSession() as sess:
            return await accept_invite(sess, uid, raw_token)

    results = await asyncio.gather(_try_accept(u1), _try_accept(u2), return_exceptions=True)
    successes = [r for r in results if not isinstance(r, Exception)]
    errors = [r for r in results if isinstance(r, AppError)]
    assert len(successes) == 1
    assert len(errors) == 1
    assert errors[0].status_code == 410
    assert errors[0].code == "invite_used_up"

    async with RaceSession() as check_db:
        added_members = (
            await check_db.execute(
                select(TripMember).where(
                    TripMember.trip_id == trip_id,
                    TripMember.user_id.in_([u1, u2]),
                )
            )
        ).scalars().all()
        assert len(added_members) == 1
    await race_engine.dispose()
