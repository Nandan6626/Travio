from datetime import datetime, timedelta, timezone
import uuid
from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.planning import PlanningSession
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.schemas.itinerary import ItineraryInvalid, validate_itinerary
from app.schemas.trip import ApplyIn, ApplyOut
from app.services.trips.access import get_trip_for


async def _insert_day_with_items(
    db: AsyncSession,
    trip_id: uuid.UUID,
    day_data,
    day_date,
) -> int:
    """Create a TripDay and its TripItem children; return count of added items."""
    day_row = TripDay(
        trip_id=trip_id,
        day_number=day_data.day,
        date=day_date,
        title=day_data.title,
        summary=day_data.summary,
        weather=(
            day_data.weather.model_dump(mode="json")
            if day_data.weather is not None
            else None
        ),
        route=(
            day_data.route.model_dump(mode="json")
            if day_data.route is not None
            else None
        ),
    )
    db.add(day_row)
    await db.flush()

    items_count = 0
    for stop in day_data.stops:
        db.add(
            TripItem(
                day_id=day_row.id,
                position=stop.order,
                name=stop.name,
                category=stop.category,
                lat=stop.lat,
                lon=stop.lon,
                start_time=stop.start_time,
                duration_min=stop.duration_min,
                travel_from_prev_min=stop.travel_from_prev_min,
                cost_estimate=stop.cost_estimate,
                cost_kind=stop.cost_kind,
                notes=stop.notes,
                place_id=stop.place_id,
            )
        )
        items_count += 1
    return items_count


async def apply_plan_to_trip(
    db: AsyncSession,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    body: ApplyIn,
) -> ApplyOut:
    """Copy a READY planning session's itinerary into a new or existing trip atomically."""
    now = datetime.now(timezone.utc)

    session_stmt = select(PlanningSession).where(
        PlanningSession.id == session_id,
        PlanningSession.user_id == user_id,
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        session_stmt = session_stmt.with_for_update()

    session = (await db.execute(session_stmt)).scalar_one_or_none()
    if session is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "not_found", "Plan not found")

    if session.status != "READY" or session.snapshot is None:
        raise AppError(
            status.HTTP_409_CONFLICT,
            "not_ready",
            "Only a finished plan can be saved to a trip.",
        )

    if (
        session.applied_trip_id is not None
        and session.applied_snapshot_version == session.snapshot_version
    ):
        raise AppError(
            status.HTTP_409_CONFLICT,
            "already_applied",
            "This plan is already saved to a trip.",
            trip_id=str(session.applied_trip_id),
        )

    try:
        itinerary = validate_itinerary(session.snapshot)
    except ItineraryInvalid as exc:
        raise AppError(
            status.HTTP_409_CONFLICT,
            "invalid_plan",
            "This plan could not be saved because its schedule data is invalid.",
        ) from exc

    try:
        replaced_days: list[int] = []
        created = body.target == "new"

        if created:
            chosen_title = (
                body.new_trip.title
                if body.new_trip and body.new_trip.title
                else itinerary.title
            )
            chosen_start = (
                body.new_trip.start_date
                if body.new_trip and body.new_trip.start_date is not None
                else itinerary.start_date
            )
            trip = Trip(
                owner_id=user_id,
                title=chosen_title[:120],
                destination_name=itinerary.destination.name[:120],
                destination_lat=itinerary.destination.lat,
                destination_lon=itinerary.destination.lon,
                start_date=chosen_start,
                num_days=itinerary.num_days,
                travelers=itinerary.travelers,
                currency=itinerary.currency,
                budget=(
                    itinerary.budget.model_dump(mode="json")
                    if itinerary.budget is not None
                    else None
                ),
                source_session_id=session.id,
            )
            db.add(trip)
            await db.flush()
            db.add(TripMember(trip_id=trip.id, user_id=user_id, role="OWNER"))
            existing_max_day = 0
        else:
            assert body.trip_id is not None
            trip, _role = await get_trip_for(db, user_id, body.trip_id, need="edit")
            existing_days = list(
                (
                    await db.execute(
                        select(TripDay).where(TripDay.trip_id == trip.id)
                    )
                )
                .scalars()
                .all()
            )
            existing_by_num = {d.day_number: d for d in existing_days}
            existing_max_day = max(existing_by_num.keys(), default=0)

            incoming_nums = [d.day for d in itinerary.days]
            conflicts = sorted(n for n in incoming_nums if n in existing_by_num)
            if conflicts:
                if body.on_conflict == "fail":
                    days_str = ", ".join(str(n) for n in conflicts)
                    raise AppError(
                        status.HTTP_409_CONFLICT,
                        "day_conflict",
                        f"This trip already has days {days_str}.",
                        conflicting_days=conflicts,
                    )
                for day_num in conflicts:
                    await db.delete(existing_by_num[day_num])
                await db.flush()
                replaced_days = conflicts

            if trip.start_date is None and itinerary.start_date is not None:
                trip.start_date = itinerary.start_date
            if not trip.destination_name:
                trip.destination_name = itinerary.destination.name[:120]
                trip.destination_lat = itinerary.destination.lat
                trip.destination_lon = itinerary.destination.lon
            if trip.budget is None and itinerary.budget is not None:
                trip.budget = itinerary.budget.model_dump(mode="json")

        base_date = trip.start_date
        days_added = 0
        items_added = 0

        for day_data in itinerary.days:
            day_date = (
                base_date + timedelta(days=day_data.day - 1)
                if base_date is not None
                else None
            )
            items_added += await _insert_day_with_items(db, trip.id, day_data, day_date)
            days_added += 1

        trip.num_days = max(existing_max_day, itinerary.num_days)
        trip.updated_at = now
        result_trip_id = trip.id

        session.applied_trip_id = trip.id
        session.applied_snapshot_version = session.snapshot_version
        session.applied_at = now
        session.updated_at = now

        await db.commit()
        db.expire_all()
        return ApplyOut(
            trip_id=result_trip_id,
            created=created,
            replaced_days=replaced_days,
            days_added=days_added,
            items_added=items_added,
        )
    except Exception:
        await db.rollback()
        raise
