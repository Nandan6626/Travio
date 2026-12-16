import uuid
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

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


async def get_trip_for(
    db: AsyncSession,
    user_id: uuid.UUID,
    trip_id: uuid.UUID,
    need: str = "view",
    *,
    load_details: bool = False,
) -> tuple[Trip, str]:
    """Load a trip if user_id is a member with at least `need` permission."""
    stmt = (
        select(Trip, TripMember.role)
        .join(TripMember, TripMember.trip_id == Trip.id)
        .where(Trip.id == trip_id, TripMember.user_id == user_id)
    )
    if load_details:
        stmt = stmt.options(
            selectinload(Trip.days).selectinload(TripDay.items),
        ).execution_options(populate_existing=True)

    row = (await db.execute(stmt)).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found",
        )

    trip, role = row[0], row[1]
    required_rank = NEED.get(need, 1)
    if ROLE_RANK.get(role, 0) < required_rank:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to change this trip.",
        )

    return trip, role


async def list_trips_for(
    db: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[tuple[Trip, str, int, int]], bool]:
    """List trips where user_id is a member, newest updated first, with counts."""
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

    day_col = func.coalesce(day_counts_sq.c.day_count, 0).label("day_count")
    stop_col = func.coalesce(stop_counts_sq.c.stop_count, 0).label("stop_count")

    stmt = (
        select(Trip, TripMember.role, day_col, stop_col)
        .join(TripMember, TripMember.trip_id == Trip.id)
        .outerjoin(day_counts_sq, day_counts_sq.c.trip_id == Trip.id)
        .outerjoin(stop_counts_sq, stop_counts_sq.c.trip_id == Trip.id)
        .where(TripMember.user_id == user_id)
        .order_by(Trip.updated_at.desc(), Trip.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )

    rows = (await db.execute(stmt)).all()
    has_more = len(rows) > limit
    trimmed = [(r[0], r[1], int(r[2]), int(r[3])) for r in rows[:limit]]
    return trimmed, has_more
