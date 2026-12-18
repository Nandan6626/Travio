from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
import uuid
from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.models.profile import Profile
from app.models.trip import Trip, TripMember
from app.models.trip_invite import TripInvite
from app.schemas.invite import (
    InviteAcceptOut,
    InviteCreatedOut,
    InviteOut,
    InvitePreviewOut,
)
from app.services.trips.access import (
    format_owner_name,
    get_membership,
    require_trip_role,
)

_TOKEN_FORMAT_RE = re.compile(r"^[A-Za-z0-9_-]{20,100}$")
_HIDE_OLD_AFTER_DAYS = 30


def hash_token(raw_token: str) -> str:
    """Return the lowercase SHA-256 hex digest for an invite token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_invite_status(invite: TripInvite, now: datetime | None = None) -> str:
    """Derive current invite status (active | revoked | expired | used_up)."""
    ref = now or _utc_now()
    if invite.revoked_at is not None:
        return "revoked"
    if _as_utc(invite.expires_at) <= ref:
        return "expired"
    if invite.use_count >= invite.max_uses:
        return "used_up"
    return "active"


def _compute_trip_end_date(trip: Trip):
    if trip.start_date is None:
        return None
    if trip.num_days <= 1:
        return trip.start_date
    return trip.start_date + timedelta(days=trip.num_days - 1)


async def _resolve_valid_invite(
    db: AsyncSession,
    raw_token: str,
    now: datetime,
) -> TripInvite:
    """Validate token syntax, look up hash, and enforce active invite rules."""
    if not _TOKEN_FORMAT_RE.match(raw_token):
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "invite_not_found",
            "This invite link isn't valid.",
        )

    digest = hash_token(raw_token)
    invite = (
        await db.execute(select(TripInvite).where(TripInvite.token_hash == digest))
    ).scalar_one_or_none()
    if invite is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "invite_not_found",
            "This invite link isn't valid.",
        )

    if invite.revoked_at is not None:
        raise AppError(
            status.HTTP_410_GONE,
            "invite_revoked",
            "This invite link was turned off by the owner.",
        )
    if _as_utc(invite.expires_at) <= now:
        raise AppError(
            status.HTTP_410_GONE,
            "invite_expired",
            "This invite link has expired. Ask the owner for a new one.",
        )
    if invite.use_count >= invite.max_uses:
        raise AppError(
            status.HTTP_410_GONE,
            "invite_used_up",
            "This invite link has been used the maximum number of times.",
        )
    return invite


async def create_invite(
    db: AsyncSession,
    trip_id: uuid.UUID,
    owner_id: uuid.UUID,
    *,
    role: str,
    expires_in_days: int,
    max_uses: int,
    settings: Settings,
) -> InviteCreatedOut:
    """Create a hashed invite link for a trip (OWNER only), returning raw token once."""
    await require_trip_role(db, trip_id, owner_id, "OWNER")

    now = _utc_now()
    active_count = (
        await db.execute(
            select(func.count())
            .select_from(TripInvite)
            .where(
                TripInvite.trip_id == trip_id,
                TripInvite.revoked_at.is_(None),
                TripInvite.expires_at > now,
                TripInvite.use_count < TripInvite.max_uses,
            )
        )
    ).scalar_one()

    if active_count >= settings.invite_max_active_per_trip:
        raise AppError(
            status.HTTP_409_CONFLICT,
            "too_many_invites",
            f"You can have up to {settings.invite_max_active_per_trip} active invite links per trip. Revoke an old link first.",
        )

    raw_token = secrets.token_urlsafe(32)
    expires_at = now + timedelta(days=expires_in_days)
    invite = TripInvite(
        trip_id=trip_id,
        created_by=owner_id,
        role=role,
        token_hash=hash_token(raw_token),
        expires_at=expires_at,
        max_uses=max_uses,
        use_count=0,
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)

    return InviteCreatedOut(
        id=invite.id,
        role=invite.role,
        expires_at=invite.expires_at,
        max_uses=invite.max_uses,
        use_count=invite.use_count,
        token=raw_token,
        url_path=f"/invite/{raw_token}",
    )


async def list_invites(
    db: AsyncSession,
    trip_id: uuid.UUID,
    owner_id: uuid.UUID,
) -> list[InviteOut]:
    """List trip invites (OWNER only), newest first, hiding revoked/expired > 30 days."""
    await require_trip_role(db, trip_id, owner_id, "OWNER")

    now = _utc_now()
    cutoff = now - timedelta(days=_HIDE_OLD_AFTER_DAYS)
    rows = (
        await db.execute(
            select(TripInvite)
            .where(TripInvite.trip_id == trip_id)
            .order_by(TripInvite.created_at.desc())
        )
    ).scalars().all()

    items: list[InviteOut] = []
    for row in rows:
        if row.revoked_at is not None and _as_utc(row.revoked_at) < cutoff:
            continue
        if _as_utc(row.expires_at) < cutoff:
            continue
        items.append(
            InviteOut(
                id=row.id,
                role=row.role,
                expires_at=row.expires_at,
                max_uses=row.max_uses,
                use_count=row.use_count,
                revoked_at=row.revoked_at,
                created_at=row.created_at,
                last_used_at=row.last_used_at,
                status=compute_invite_status(row, now),
            )
        )
    return items


async def revoke_invite(
    db: AsyncSession,
    trip_id: uuid.UUID,
    owner_id: uuid.UUID,
    invite_id: uuid.UUID,
) -> None:
    """Revoke an invite belonging to trip_id (OWNER only, idempotent)."""
    await require_trip_role(db, trip_id, owner_id, "OWNER")

    row = (
        await db.execute(
            select(TripInvite).where(
                TripInvite.id == invite_id,
                TripInvite.trip_id == trip_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "invite_not_found",
            "Invite not found.",
        )

    if row.revoked_at is None:
        row.revoked_at = _utc_now()
        await db.commit()


async def preview_invite(
    db: AsyncSession,
    user_id: uuid.UUID,
    raw_token: str,
) -> InvitePreviewOut:
    """Return safe trip metadata for an active invite token without joining."""
    now = _utc_now()
    invite = await _resolve_valid_invite(db, raw_token, now)

    trip = await db.get(Trip, invite.trip_id)
    if trip is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "invite_not_found",
            "This invite link isn't valid.",
        )

    inviter = await db.get(Profile, invite.created_by)
    member_count = (
        await db.execute(
            select(func.count())
            .select_from(TripMember)
            .where(TripMember.trip_id == invite.trip_id)
        )
    ).scalar_one()
    existing = await get_membership(db, invite.trip_id, user_id)

    return InvitePreviewOut(
        trip_id=invite.trip_id if existing is not None else None,
        trip_title=trip.title,
        city=trip.destination_name,
        start_date=trip.start_date,
        end_date=_compute_trip_end_date(trip),
        member_count=int(member_count),
        role=invite.role,
        invited_by=format_owner_name(inviter.display_name if inviter else None),
        expires_at=invite.expires_at,
        already_member=existing is not None,
        your_role=existing.role if existing is not None else None,
    )


async def accept_invite(
    db: AsyncSession,
    user_id: uuid.UUID,
    raw_token: str,
) -> tuple[InviteAcceptOut, bool]:
    """Atomically claim an invite use slot and add user_id to trip_members."""
    now = _utc_now()
    invite = await _resolve_valid_invite(db, raw_token, now)

    existing = await get_membership(db, invite.trip_id, user_id)
    if existing is not None:
        return (
            InviteAcceptOut(
                trip_id=invite.trip_id,
                role=existing.role,
                already_member=True,
            ),
            False,
        )

    claimed = await db.execute(
        update(TripInvite)
        .where(
            TripInvite.id == invite.id,
            TripInvite.revoked_at.is_(None),
            TripInvite.expires_at > now,
            TripInvite.use_count < TripInvite.max_uses,
        )
        .values(
            use_count=TripInvite.use_count + 1,
            last_used_at=now,
        )
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        # Re-read state cleanly to return accurate 410 reason
        await _resolve_valid_invite(db, raw_token, _utc_now())
        raise AppError(
            status.HTTP_410_GONE,
            "invite_used_up",
            "This invite link has been used the maximum number of times.",
        )

    member = TripMember(
        trip_id=invite.trip_id,
        user_id=user_id,
        role=invite.role,
    )
    db.add(member)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing_after = await get_membership(db, invite.trip_id, user_id)
        if existing_after is not None:
            return (
                InviteAcceptOut(
                    trip_id=invite.trip_id,
                    role=existing_after.role,
                    already_member=True,
                ),
                False,
            )
        raise

    return (
        InviteAcceptOut(
            trip_id=invite.trip_id,
            role=member.role,
            already_member=False,
        ),
        True,
    )
