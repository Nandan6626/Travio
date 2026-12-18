from datetime import datetime, timedelta, timezone
import re
import secrets
import uuid
from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError
from app.models.trip import Trip, TripDay
from app.schemas.sharing import (
    PublicBudgetOut,
    PublicDayOut,
    PublicStopOut,
    PublicTripOut,
    SharingOut,
    SharingUpdateIn,
)
from app.services.trips.access import require_trip_role

_SHARE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{20,64}$")


def generate_share_token() -> str:
    """Create a 32-character URL-safe share token."""
    return secrets.token_urlsafe(24)


def is_valid_share_token(token: str | None) -> bool:
    """Check whether a token matches the expected unguessable URL-safe shape."""
    return bool(token and _SHARE_TOKEN_RE.match(token))


def _sharing_out(trip: Trip, role: str) -> SharingOut:
    enabled = bool(trip.share_token and trip.share_enabled_at is not None)
    return SharingOut(
        enabled=enabled,
        url_path=f"/share/{trip.share_token}" if enabled else None,
        show_budget=bool(trip.share_show_budget),
        enabled_at=trip.share_enabled_at if enabled else None,
        can_manage=(role == "OWNER"),
    )


async def get_sharing(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
) -> SharingOut:
    """Return the current public sharing status for any trip member."""
    trip, member = await require_trip_role(db, trip_id, caller_id, "VIEWER")
    return _sharing_out(trip, member.role)


async def update_sharing(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    data: SharingUpdateIn,
) -> SharingOut:
    """Enable/disable public sharing or toggle budget visibility without bumping updated_at."""
    trip, member = await require_trip_role(db, trip_id, caller_id, "OWNER")
    now = datetime.now(timezone.utc)

    if data.enabled:
        next_token = trip.share_token or generate_share_token()
        next_enabled_at = trip.share_enabled_at or now
    else:
        next_token = None
        next_enabled_at = None

    # Update sharing metadata via Core UPDATE keeping updated_at unchanged
    # so sharing toggles never trigger stale-edit conflicts for collaborators.
    await db.execute(
        update(Trip)
        .where(Trip.id == trip.id)
        .values(
            share_token=next_token,
            share_enabled_at=next_enabled_at,
            share_show_budget=bool(data.show_budget),
            updated_at=trip.updated_at,
        )
    )
    await db.commit()
    await db.refresh(trip)
    return _sharing_out(trip, member.role)


async def reset_share_link(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
) -> SharingOut:
    """Replace the active share token with a new one without bumping updated_at."""
    trip, member = await require_trip_role(db, trip_id, caller_id, "OWNER")
    if not (trip.share_token and trip.share_enabled_at is not None):
        raise AppError(
            status.HTTP_409_CONFLICT,
            "sharing_off",
            "Turn on public sharing before resetting the link.",
        )

    now = datetime.now(timezone.utc)
    await db.execute(
        update(Trip)
        .where(Trip.id == trip.id)
        .values(
            share_token=generate_share_token(),
            share_enabled_at=now,
            updated_at=trip.updated_at,
        )
    )
    await db.commit()
    await db.refresh(trip)
    return _sharing_out(trip, member.role)


def _extract_public_budget(trip: Trip) -> PublicBudgetOut | None:
    if not trip.share_show_budget:
        return None
    raw = trip.budget
    if isinstance(raw, dict) and "total_estimate" in raw:
        raw_breakdown = raw.get("breakdown")
        clean_breakdown: dict[str, float] = {}
        if isinstance(raw_breakdown, dict):
            for key, val in raw_breakdown.items():
                if isinstance(key, str) and isinstance(val, (int, float)):
                    clean_breakdown[key] = float(val)
        return PublicBudgetOut(
            total_estimate=float(raw.get("total_estimate") or 0),
            per_person=float(raw.get("per_person") or 0),
            breakdown=clean_breakdown,
            note=raw.get("note") if isinstance(raw.get("note"), str) else None,
        )

    # Fallback when trip has stop estimates but no stored snapshot budget object
    travelers = max(1, int(trip.travelers or 1))
    per_person_sum = 0.0
    any_cost = False
    for day in trip.days:
        for item in day.items:
            if item.cost_estimate is not None:
                per_person_sum += float(item.cost_estimate)
                any_cost = True
    if not any_cost:
        return None
    total = round(per_person_sum * travelers, 2)
    return PublicBudgetOut(
        total_estimate=total,
        per_person=round(per_person_sum, 2),
        breakdown={"activities": total},
        note="Planned stop estimates only; bookings and personal expenses are omitted.",
    )


def build_public_trip(trip: Trip) -> PublicTripOut:
    """Single strict allow-list projection of a Trip for unauthenticated public viewing."""
    end_date = None
    if trip.start_date is not None and trip.num_days > 0:
        end_date = trip.start_date + timedelta(days=trip.num_days - 1)

    sorted_days = sorted(trip.days, key=lambda d: d.day_number)
    public_days: list[PublicDayOut] = []
    for day in sorted_days:
        sorted_items = sorted(day.items, key=lambda i: i.position)
        stops = [
            PublicStopOut(
                order=item.position,
                name=item.name,
                category=item.category,
                lat=item.lat,
                lon=item.lon,
                start_time=item.start_time,
                duration_min=item.duration_min,
                travel_from_prev_min=item.travel_from_prev_min,
            )
            for item in sorted_items
        ]
        public_days.append(
            PublicDayOut(
                day=day.day_number,
                date=day.date,
                title=day.title,
                summary=day.summary,
                weather=day.weather,
                route=day.route,
                stops=stops,
            )
        )

    return PublicTripOut(
        title=trip.title,
        destination_name=trip.destination_name,
        destination_lat=trip.destination_lat,
        destination_lon=trip.destination_lon,
        start_date=trip.start_date,
        end_date=end_date,
        num_days=trip.num_days,
        travelers=trip.travelers,
        currency=trip.currency,
        budget=_extract_public_budget(trip),
        days=public_days,
    )


async def get_public_trip_by_token(
    db: AsyncSession,
    token: str,
) -> PublicTripOut:
    """Look up an actively shared trip by token and project it with build_public_trip."""
    if not is_valid_share_token(token):
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "share_not_found",
            "This share link is not valid or has been turned off.",
        )

    stmt = (
        select(Trip)
        .options(selectinload(Trip.days).selectinload(TripDay.items))
        .where(
            Trip.share_token == token,
            Trip.share_enabled_at.is_not(None),
        )
    )
    trip = (await db.execute(stmt)).scalar_one_or_none()
    if trip is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "share_not_found",
            "This share link is not valid or has been turned off.",
        )
    return build_public_trip(trip)
