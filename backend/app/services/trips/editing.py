from datetime import datetime, timedelta, timezone
import uuid
from fastapi import HTTPException, status
from sqlalchemy import delete, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError
from app.models.trip import Trip, TripDay, TripItem
from app.models.trip_social import StopVote, TripComment
from app.schemas.trip_edit import DayCreateIn, DayOrderIn, DayUpdateIn, ItemCreateIn, ItemUpdateIn
from app.services.osrm import OsrmClient
from app.services.trips.routing import recompute_day

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
MAX_DAYS = 30
MAX_ITEMS_PER_DAY = 15


def _utc_ms(value: datetime) -> int:
    normalized = (
        value.replace(tzinfo=timezone.utc)
        if value.tzinfo is None
        else value.astimezone(timezone.utc)
    )
    return (normalized - _EPOCH) // timedelta(milliseconds=1)


def check_not_stale(trip: Trip, base_updated_at: datetime) -> None:
    """Reject stale writes with 409 code='stale' when trip.updated_at changed."""
    if _utc_ms(trip.updated_at) != _utc_ms(base_updated_at):
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="stale",
            detail="This trip was changed by someone else. Reload to see the latest.",
        )


def _touch_trip(trip: Trip, prev_updated_at: datetime | None = None) -> None:
    now = datetime.now(timezone.utc)
    if prev_updated_at is None and "updated_at" not in inspect(trip).unloaded:
        prev_updated_at = trip.updated_at
    if prev_updated_at is not None and _utc_ms(now) <= _utc_ms(prev_updated_at):
        curr = (
            prev_updated_at.replace(tzinfo=timezone.utc)
            if prev_updated_at.tzinfo is None
            else prev_updated_at.astimezone(timezone.utc)
        )
        now = curr + timedelta(milliseconds=2)
    trip.updated_at = now


async def _get_owned_day(
    db: AsyncSession,
    trip_id: uuid.UUID,
    day_id: uuid.UUID,
    *,
    load_items: bool = False,
) -> TripDay:
    stmt = select(TripDay).where(TripDay.id == day_id, TripDay.trip_id == trip_id)
    if load_items:
        stmt = stmt.options(selectinload(TripDay.items))
    day = (await db.execute(stmt)).scalar_one_or_none()
    if day is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Day not found",
        )
    return day


async def add_day(
    db: AsyncSession,
    trip: Trip,
    body: DayCreateIn,
) -> TripDay:
    """Append a new day to the trip after checking staleness and max day cap."""
    check_not_stale(trip, body.base_updated_at)
    if trip.num_days >= MAX_DAYS:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="too_many_days",
            detail=f"A trip can have at most {MAX_DAYS} days.",
        )

    new_num = trip.num_days + 1
    day_date = (
        trip.start_date + timedelta(days=new_num - 1)
        if trip.start_date is not None
        else None
    )
    day = TripDay(
        trip_id=trip.id,
        day_number=new_num,
        date=day_date,
        title=body.title or f"Day {new_num}",
    )
    db.add(day)
    trip.num_days = new_num
    _touch_trip(trip)
    await db.commit()
    await db.refresh(day)
    return day


async def update_day(
    db: AsyncSession,
    trip: Trip,
    day_id: uuid.UUID,
    body: DayUpdateIn,
) -> TripDay:
    """Update title and/or summary on a trip day."""
    check_not_stale(trip, body.base_updated_at)
    day = await _get_owned_day(db, trip.id, day_id)

    fields = body.model_fields_set
    if "title" in fields and body.title is not None:
        day.title = body.title
    if "summary" in fields:
        day.summary = body.summary

    _touch_trip(trip)
    await db.commit()
    await db.refresh(day)
    return day


async def delete_day(
    db: AsyncSession,
    trip: Trip,
    day_id: uuid.UUID,
    base_updated_at: datetime,
) -> None:
    """Delete a day, shift later day numbers down without gaps, and recompute dates."""
    check_not_stale(trip, base_updated_at)
    day = await _get_owned_day(db, trip.id, day_id)
    day_item_ids = select(TripItem.id).where(TripItem.day_id == day.id)
    await db.execute(delete(StopVote).where(StopVote.item_id.in_(day_item_ids)))
    await db.execute(delete(TripComment).where(TripComment.day_id == day.id))
    await db.delete(day)
    await db.flush()

    remaining = list(
        (
            await db.execute(
                select(TripDay)
                .where(TripDay.trip_id == trip.id)
                .order_by(TripDay.day_number.asc())
            )
        )
        .scalars()
        .all()
    )

    if remaining:
        # Two-phase positive offset avoids unique (trip_id, day_number) conflicts
        # while satisfying CheckConstraint("day_number >= 1") on both SQLite and PostgreSQL.
        for item_day in remaining:
            item_day.day_number = item_day.day_number + 1000
        await db.flush()

        for new_num, item_day in enumerate(remaining, start=1):
            item_day.day_number = new_num
            item_day.date = (
                trip.start_date + timedelta(days=new_num - 1)
                if trip.start_date is not None
                else None
            )
        await db.flush()

    trip.num_days = len(remaining)
    _touch_trip(trip)
    await db.commit()


async def add_item(
    db: AsyncSession,
    trip: Trip,
    day_id: uuid.UUID,
    body: ItemCreateIn,
    osrm: OsrmClient | None,
) -> TripItem:
    """Insert a stop into a trip day, maintain 1..n positions, and recompute routing."""
    check_not_stale(trip, body.base_updated_at)
    day = await _get_owned_day(db, trip.id, day_id, load_items=True)

    existing = sorted(day.items, key=lambda i: i.position)
    if len(existing) >= MAX_ITEMS_PER_DAY:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="too_many_stops",
            detail=f"A day can have at most {MAX_ITEMS_PER_DAY} stops.",
        )

    insert_idx = (
        min(len(existing), max(0, body.position - 1))
        if body.position is not None
        else len(existing)
    )
    new_item = TripItem(
        day_id=day.id,
        position=insert_idx + 1,
        name=body.name,
        category=body.category,
        lat=body.lat,
        lon=body.lon,
        place_id=body.place_id,
        start_time=body.start_time,
        duration_min=body.duration_min,
        cost_estimate=body.cost_estimate,
        cost_kind="estimated",
        notes=body.notes,
    )
    db.add(new_item)

    ordered = [*existing[:insert_idx], new_item, *existing[insert_idx:]]
    for pos, item in enumerate(ordered, start=1):
        item.position = pos

    await db.flush()
    await recompute_day(day, ordered, osrm, allow_osrm=True)
    _touch_trip(trip)
    await db.commit()
    await db.refresh(new_item)
    return new_item


async def update_item(
    db: AsyncSession,
    trip: Trip,
    item_id: uuid.UUID,
    body: ItemUpdateIn,
) -> TripItem:
    """Update editable fields of a stop belonging to the trip."""
    check_not_stale(trip, body.base_updated_at)
    row = (
        await db.execute(
            select(TripItem)
            .join(TripDay, TripItem.day_id == TripDay.id)
            .where(TripItem.id == item_id, TripDay.trip_id == trip.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stop not found",
        )

    fields = body.model_fields_set
    if "name" in fields and body.name is not None:
        row.name = body.name
    if "start_time" in fields:
        row.start_time = body.start_time
    if "duration_min" in fields:
        row.duration_min = body.duration_min
    if "cost_estimate" in fields:
        row.cost_estimate = body.cost_estimate
        row.cost_kind = "estimated"
    if "notes" in fields:
        row.notes = body.notes

    _touch_trip(trip)
    await db.commit()
    await db.refresh(row)
    return row


async def delete_item(
    db: AsyncSession,
    trip: Trip,
    item_id: uuid.UUID,
    base_updated_at: datetime,
    osrm: OsrmClient | None,
) -> None:
    """Delete a stop from its day, renumber remaining items, and recompute routing."""
    check_not_stale(trip, base_updated_at)
    pair = (
        await db.execute(
            select(TripItem, TripDay)
            .join(TripDay, TripItem.day_id == TripDay.id)
            .where(TripItem.id == item_id, TripDay.trip_id == trip.id)
        )
    ).first()
    if pair is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stop not found",
        )
    item, day = pair[0], pair[1]
    await db.execute(delete(StopVote).where(StopVote.item_id == item.id))
    await db.delete(item)
    await db.flush()

    remaining = list(
        (
            await db.execute(
                select(TripItem)
                .where(TripItem.day_id == day.id)
                .order_by(TripItem.position.asc())
            )
        )
        .scalars()
        .all()
    )
    for pos, rem_item in enumerate(remaining, start=1):
        rem_item.position = pos

    await recompute_day(day, remaining, osrm, allow_osrm=True)
    _touch_trip(trip)
    await db.commit()


async def set_day_order(
    db: AsyncSession,
    trip: Trip,
    day_id: uuid.UUID,
    body: DayOrderIn,
    osrm: OsrmClient | None,
) -> None:
    """Set the complete ordered stop list for a day, moving items from other days if included."""
    check_not_stale(trip, body.base_updated_at)
    target_day = await _get_owned_day(db, trip.id, day_id)

    if len(set(body.item_ids)) != len(body.item_ids):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Duplicate item id in day order",
        )

    all_trip_items = list(
        (
            await db.execute(
                select(TripItem)
                .join(TripDay, TripItem.day_id == TripDay.id)
                .where(TripDay.trip_id == trip.id)
            )
        )
        .scalars()
        .all()
    )
    by_id = {item.id: item for item in all_trip_items}

    for iid in body.item_ids:
        if iid not in by_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="unknown item",
            )

    requested_set = set(body.item_ids)
    for item in all_trip_items:
        if item.day_id == target_day.id and item.id not in requested_set:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="missing item",
            )

    if len(body.item_ids) > MAX_ITEMS_PER_DAY:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="too_many_stops",
            detail=f"A day can have at most {MAX_ITEMS_PER_DAY} stops.",
        )

    source_day_ids: list[uuid.UUID] = []
    target_items: list[TripItem] = []
    for pos, iid in enumerate(body.item_ids, start=1):
        item = by_id[iid]
        if item.day_id != target_day.id and item.day_id not in source_day_ids:
            source_day_ids.append(item.day_id)
        item.day_id = target_day.id
        item.position = pos
        target_items.append(item)

    await db.flush()

    affected: list[tuple[TripDay, list[TripItem]]] = [(target_day, target_items)]
    for src_day_id in source_day_ids:
        src_day = await db.get(TripDay, src_day_id)
        if src_day is None:
            continue
        src_items = list(
            (
                await db.execute(
                    select(TripItem)
                    .where(TripItem.day_id == src_day.id)
                    .order_by(TripItem.position.asc())
                )
            )
            .scalars()
            .all()
        )
        for pos, src_item in enumerate(src_items, start=1):
            src_item.position = pos
        affected.append((src_day, src_items))

    await db.flush()

    for idx, (affected_day, affected_items) in enumerate(affected):
        await recompute_day(
            affected_day,
            affected_items,
            osrm,
            allow_osrm=(idx < 2),
        )

    _touch_trip(trip)
    await db.commit()
