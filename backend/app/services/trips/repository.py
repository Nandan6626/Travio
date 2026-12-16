from datetime import datetime, timedelta, timezone
import uuid
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.planning import PlanningSession
from app.models.trip import Trip, TripDay, TripMember
from app.schemas.trip import TripCreateIn, TripUpdateIn
from app.services.trips.editing import _touch_trip, check_not_stale


async def create_trip(
    db: AsyncSession,
    user_id: uuid.UUID,
    data: TripCreateIn,
) -> Trip:
    """Create a trip and its OWNER membership row in one transaction."""
    trip = Trip(
        owner_id=user_id,
        title=data.title,
        destination_name=data.destination_name,
        start_date=data.start_date,
        travelers=data.travelers,
        num_days=0,
        currency="INR",
    )
    db.add(trip)
    await db.flush()

    member = TripMember(
        trip_id=trip.id,
        user_id=user_id,
        role="OWNER",
    )
    db.add(member)
    await db.commit()
    await db.refresh(trip)
    return trip


async def update_trip(
    db: AsyncSession,
    trip: Trip,
    data: TripUpdateIn,
) -> Trip:
    """Update trip basics and recompute day dates when start_date changes."""
    prev_updated_at = trip.updated_at
    if data.base_updated_at is not None:
        check_not_stale(trip, data.base_updated_at)

    fields = data.model_fields_set
    if "title" in fields and data.title is not None:
        trip.title = data.title
    if "travelers" in fields and data.travelers is not None:
        trip.travelers = data.travelers
    if "start_date" in fields:
        trip.start_date = data.start_date
        result = await db.execute(
            select(TripDay).where(TripDay.trip_id == trip.id)
        )
        for day_row in result.scalars().all():
            if data.start_date is not None:
                day_row.date = data.start_date + timedelta(days=day_row.day_number - 1)
            else:
                day_row.date = None

    _touch_trip(trip, prev_updated_at)
    await db.commit()
    await db.refresh(trip)
    return trip


async def delete_trip(db: AsyncSession, trip: Trip) -> None:
    """Clear referencing planning_sessions links and delete the trip."""
    now = datetime.now(timezone.utc)
    await db.execute(
        update(PlanningSession)
        .where(PlanningSession.applied_trip_id == trip.id)
        .values(applied_trip_id=None, updated_at=now)
    )
    await db.delete(trip)
    await db.commit()
