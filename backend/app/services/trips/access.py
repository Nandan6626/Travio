from datetime import date
import uuid
from fastapi import status
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember

ROLE_RANK: dict[str, int] = {
    "VIEWER": 1,
    "EDITOR": 2,
    "OWNER": 3,
}

NEED: dict[str, int] = {
    "view": 1,
    "edit": 2,
    "owner": 3,
}


def format_owner_name(raw_name: str | None) -> str:
    cleaned = raw_name.strip() if isinstance(raw_name, str) else ""
    return cleaned or "Travio traveller"


def _required_rank(min_role_or_need: str) -> int:
    upper = min_role_or_need.upper()
    if upper in ROLE_RANK:
        return ROLE_RANK[upper]
    return NEED.get(min_role_or_need.lower(), 1)


def _sql_end_date(db: AsyncSession):
    """Portable SQL expression for inclusive trip end_date (start_date + max(num_days - 1, 0))."""
    dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect == "postgresql":
        return Trip.start_date + func.greatest(Trip.num_days - 1, 0)
    return func.date(
        Trip.start_date,
        func.printf("+%d days", func.max(Trip.num_days - 1, 0)),
    )


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def get_membership(
    db: AsyncSession,
    trip_id: uuid.UUID,
    user_id: uuid.UUID,
) -> TripMember | None:
    """Return the TripMember row for user_id on trip_id, or None if not a member."""
    stmt = select(TripMember).where(
        TripMember.trip_id == trip_id,
        TripMember.user_id == user_id,
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def require_trip_role(
    db: AsyncSession,
    trip_id: uuid.UUID,
    user_id: uuid.UUID,
    min_role: str = "VIEWER",
    *,
    load_details: bool = False,
) -> tuple[Trip, TripMember]:
    """Centralized trip membership and minimum-role guard (404 stranger, 403 insufficient rank)."""
    stmt = (
        select(Trip, TripMember)
        .join(TripMember, TripMember.trip_id == Trip.id)
        .where(Trip.id == trip_id, TripMember.user_id == user_id)
    )
    if load_details:
        stmt = stmt.options(
            selectinload(Trip.days).selectinload(TripDay.items),
            selectinload(Trip.members),
        ).execution_options(populate_existing=True)

    row = (await db.execute(stmt)).first()
    if row is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "not_found",
            "Trip not found.",
        )

    trip, member = row[0], row[1]
    required_rank = _required_rank(min_role)
    if ROLE_RANK.get(member.role, 0) < required_rank:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "You don't have permission to change this trip.",
        )

    return trip, member


async def get_trip_for(
    db: AsyncSession,
    user_id: uuid.UUID,
    trip_id: uuid.UUID,
    need: str = "view",
    *,
    load_details: bool = False,
) -> tuple[Trip, str]:
    """Load a trip if user_id is a member with at least `need` permission."""
    trip, member = await require_trip_role(
        db,
        trip_id,
        user_id,
        need,
        load_details=load_details,
    )
    return trip, member.role


async def resolve_owner_name(db: AsyncSession, owner_id: uuid.UUID) -> str:
    """Return the owner's public display name without exposing their email."""
    name = (
        await db.execute(select(Profile.display_name).where(Profile.id == owner_id))
    ).scalar_one_or_none()
    return format_owner_name(name)


def require_comment_edit_allowed(
    author_id: uuid.UUID,
    caller_id: uuid.UUID,
) -> None:
    """Enforce author-only edit rule (even trip OWNER cannot edit another member's comment)."""
    if author_id != caller_id:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "Only the author can edit this comment.",
        )


def require_comment_delete_allowed(
    member_role: str,
    author_id: uuid.UUID,
    caller_id: uuid.UUID,
) -> None:
    """Allow comment deletion only for the author or the trip OWNER."""
    if author_id != caller_id and ROLE_RANK.get(member_role, 0) < ROLE_RANK["OWNER"]:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "forbidden",
            "Only the author or the trip owner can delete this comment.",
        )


async def list_trips_for(
    db: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
    *,
    when: str = "upcoming",
    q: str | None = None,
    today: date | None = None,
) -> tuple[list[tuple[Trip, str, int, int, int]], bool, dict[str, int]]:
    """List trips where user_id is a member with filter, search, counts, and member counts."""
    ref_today = today or date.today()
    end_expr = _sql_end_date(db)

    upcoming_cond = Trip.start_date.is_not(None) & (end_expr >= ref_today)
    past_cond = Trip.start_date.is_not(None) & (end_expr < ref_today)
    undated_cond = Trip.start_date.is_(None)

    counts_row = (
        await db.execute(
            select(
                func.coalesce(func.sum(case((upcoming_cond, 1), else_=0)), 0).label("upcoming"),
                func.coalesce(func.sum(case((past_cond, 1), else_=0)), 0).label("past"),
                func.coalesce(func.sum(case((undated_cond, 1), else_=0)), 0).label("undated"),
            )
            .select_from(Trip)
            .join(TripMember, TripMember.trip_id == Trip.id)
            .where(TripMember.user_id == user_id)
        )
    ).one()
    counts = {
        "upcoming": int(counts_row.upcoming),
        "past": int(counts_row.past),
        "undated": int(counts_row.undated),
    }

    day_counts_sq = (
        select(
            TripDay.trip_id.label("trip_id"),
            func.count(TripDay.id).label("day_count"),
        )
        .group_by(TripDay.trip_id)
        .subquery()
    )
    stop_counts_sq = (
        select(
            TripDay.trip_id.label("trip_id"),
            func.count(TripItem.id).label("stop_count"),
        )
        .join(TripItem, TripItem.day_id == TripDay.id)
        .group_by(TripDay.trip_id)
        .subquery()
    )
    member_counts_sq = (
        select(
            TripMember.trip_id.label("trip_id"),
            func.count(TripMember.user_id).label("member_count"),
        )
        .group_by(TripMember.trip_id)
        .subquery()
    )

    day_col = func.coalesce(day_counts_sq.c.day_count, 0).label("day_count")
    stop_col = func.coalesce(stop_counts_sq.c.stop_count, 0).label("stop_count")
    member_col = func.coalesce(member_counts_sq.c.member_count, 1).label("member_count")

    filters = [TripMember.user_id == user_id]
    if when == "upcoming":
        filters.append(upcoming_cond)
        order_clauses = (Trip.start_date.asc(), Trip.updated_at.desc(), Trip.id.desc())
    elif when == "past":
        filters.append(past_cond)
        order_clauses = (Trip.start_date.desc(), Trip.updated_at.desc(), Trip.id.desc())
    elif when == "undated":
        filters.append(undated_cond)
        order_clauses = (Trip.updated_at.desc(), Trip.id.desc())
    else:
        order_clauses = (Trip.updated_at.desc(), Trip.id.desc())

    q_clean = q.strip() if q else ""
    if q_clean:
        pattern = f"%{_escape_like(q_clean.lower())}%"
        filters.append(
            or_(
                func.lower(Trip.title).like(pattern, escape="\\"),
                func.lower(func.coalesce(Trip.destination_name, "")).like(pattern, escape="\\"),
            )
        )

    owner_name_col = Profile.display_name.label("owner_display_name")

    stmt = (
        select(Trip, TripMember.role, day_col, stop_col, member_col, owner_name_col)
        .join(TripMember, TripMember.trip_id == Trip.id)
        .outerjoin(Profile, Profile.id == Trip.owner_id)
        .outerjoin(day_counts_sq, day_counts_sq.c.trip_id == Trip.id)
        .outerjoin(stop_counts_sq, stop_counts_sq.c.trip_id == Trip.id)
        .outerjoin(member_counts_sq, member_counts_sq.c.trip_id == Trip.id)
        .where(*filters)
        .order_by(*order_clauses)
        .offset(offset)
        .limit(limit + 1)
    )

    rows = (await db.execute(stmt)).all()
    has_more = len(rows) > limit
    trimmed = [
        (r[0], r[1], int(r[2]), int(r[3]), int(r[4]), format_owner_name(r[5]))
        for r in rows[:limit]
    ]
    return trimmed, has_more, counts
