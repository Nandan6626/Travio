from datetime import date, datetime, timedelta
from typing import Annotated, Literal
import uuid
from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile, get_osrm_client, get_today_date
from app.db.session import get_db
from app.models.profile import Profile
from app.models.trip import Trip
from app.schemas.trip import (
    TripCreateIn,
    TripDayOut,
    TripDetailOut,
    TripItemOut,
    TripListOut,
    TripSummaryOut,
    TripTabCountsOut,
    TripUpdateIn,
)
from app.schemas.trip_edit import DayCreateIn, DayOrderIn, DayUpdateIn, ItemCreateIn, ItemUpdateIn
from app.services.osrm import OsrmClient
from app.services.trips.access import get_trip_for, list_trips_for, resolve_owner_name
from app.services.trips.editing import (
    add_day,
    add_item,
    delete_day,
    delete_item,
    set_day_order,
    update_day,
    update_item,
)
from app.services.trips.repository import create_trip, delete_trip, update_trip

router = APIRouter(prefix="/trips", tags=["trips"])


def _compute_end_date(trip: Trip) -> date | None:
    if trip.start_date is None:
        return None
    if trip.num_days <= 1:
        return trip.start_date
    return trip.start_date + timedelta(days=trip.num_days - 1)


def _trip_status_and_days(trip: Trip, today: date) -> tuple[date | None, str, int | None]:
    end_date = _compute_end_date(trip)
    if trip.start_date is None or end_date is None:
        return None, "undated", None
    if end_date < today:
        return end_date, "past", None
    if trip.start_date <= today <= end_date:
        return end_date, "ongoing", None
    return end_date, "upcoming", (trip.start_date - today).days


async def _to_detail_out(
    db: AsyncSession,
    trip: Trip,
    role: str,
    today: date,
) -> TripDetailOut:
    days_sorted = sorted(trip.days, key=lambda d: d.day_number)
    day_count = len(days_sorted)
    stop_count = sum(len(d.items) for d in days_sorted)
    end_date, trip_status, days_until = _trip_status_and_days(trip, today)
    member_count = len(trip.members) if trip.members else 1
    owner_name = await resolve_owner_name(db, trip.owner_id)
    return TripDetailOut(
        id=trip.id,
        title=trip.title,
        destination_name=trip.destination_name,
        start_date=trip.start_date,
        end_date=end_date,
        num_days=trip.num_days,
        travelers=trip.travelers,
        my_role=role,
        owner_name=owner_name,
        day_count=day_count,
        stop_count=stop_count,
        member_count=member_count,
        status=trip_status,
        days_until=days_until,
        updated_at=trip.updated_at,
        currency=trip.currency,
        budget=trip.budget,
        destination_lat=trip.destination_lat,
        destination_lon=trip.destination_lon,
        source_session_id=trip.source_session_id,
        created_at=trip.created_at,
        days=[
            TripDayOut(
                id=d.id,
                day_number=d.day_number,
                date=d.date,
                title=d.title,
                summary=d.summary,
                weather=d.weather,
                route=d.route,
                items=[
                    TripItemOut.model_validate(item)
                    for item in sorted(d.items, key=lambda i: i.position)
                ],
            )
            for d in days_sorted
        ],
    )


@router.get("", response_model=TripListOut)
async def list_trips(
    when: Annotated[Literal["upcoming", "past", "undated", "all"], Query()] = "upcoming",
    q: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripListOut:
    """List trips where the current user is a member, filtered by schedule and search."""
    rows, has_more, counts = await list_trips_for(
        db,
        profile.id,
        limit,
        offset,
        when=when,
        q=q,
        today=today,
    )
    items: list[TripSummaryOut] = []
    for trip, role, day_count, stop_count, member_count, owner_name in rows:
        end_date, trip_status, days_until = _trip_status_and_days(trip, today)
        items.append(
            TripSummaryOut(
                id=trip.id,
                title=trip.title,
                destination_name=trip.destination_name,
                start_date=trip.start_date,
                end_date=end_date,
                num_days=trip.num_days,
                travelers=trip.travelers,
                my_role=role,
                owner_name=owner_name,
                day_count=day_count,
                stop_count=stop_count,
                member_count=member_count,
                status=trip_status,
                days_until=days_until,
                updated_at=trip.updated_at,
            )
        )

    return TripListOut(
        items=items,
        limit=limit,
        offset=offset,
        has_more=has_more,
        counts=TripTabCountsOut(**counts),
    )


@router.post("", response_model=TripDetailOut, status_code=status.HTTP_201_CREATED)
async def create_new_trip(
    body: TripCreateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Create an empty trip owned by the signed-in user."""
    trip = await create_trip(db, profile.id, body)
    loaded_trip, role = await get_trip_for(
        db, profile.id, trip.id, need="view", load_details=True
    )
    return await _to_detail_out(db, loaded_trip, role, today)


@router.get("/{trip_id}", response_model=TripDetailOut)
async def get_trip_detail(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Fetch a single trip with ordered days and items if the user is a member."""
    response.headers["Cache-Control"] = "no-store"
    trip, role = await get_trip_for(
        db, profile.id, trip_id, need="view", load_details=True
    )
    return await _to_detail_out(db, trip, role, today)


@router.patch("/{trip_id}", response_model=TripDetailOut)
async def patch_trip(
    trip_id: Annotated[uuid.UUID, Path()],
    body: TripUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Update trip title, start_date, or travelers (OWNER or EDITOR)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await update_trip(db, trip, body)
    loaded_trip, role = await get_trip_for(
        db, profile.id, trip.id, need="view", load_details=True
    )
    return await _to_detail_out(db, loaded_trip, role, today)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_trip(
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a trip and all its members/days/items (OWNER only)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="owner")
    await delete_trip(db, trip)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{trip_id}/days", response_model=TripDetailOut)
async def create_trip_day(
    trip_id: Annotated[uuid.UUID, Path()],
    body: DayCreateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Append a new day to an editable trip."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await add_day(db, trip, body)
    loaded, role = await get_trip_for(db, profile.id, trip.id, need="view", load_details=True)
    return await _to_detail_out(db, loaded, role, today)


@router.patch("/{trip_id}/days/{day_id}", response_model=TripDetailOut)
async def patch_trip_day(
    trip_id: Annotated[uuid.UUID, Path()],
    day_id: Annotated[uuid.UUID, Path()],
    body: DayUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Rename or update summary on a day inside an editable trip."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await update_day(db, trip, day_id, body)
    loaded, role = await get_trip_for(db, profile.id, trip.id, need="view", load_details=True)
    return await _to_detail_out(db, loaded, role, today)


@router.delete("/{trip_id}/days/{day_id}", response_model=TripDetailOut)
async def remove_trip_day(
    trip_id: Annotated[uuid.UUID, Path()],
    day_id: Annotated[uuid.UUID, Path()],
    base_updated_at: Annotated[datetime, Query()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Delete a day from an editable trip and shift later days down."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await delete_day(db, trip, day_id, base_updated_at)
    loaded, role = await get_trip_for(db, profile.id, trip.id, need="view", load_details=True)
    return await _to_detail_out(db, loaded, role, today)


@router.post("/{trip_id}/days/{day_id}/items", response_model=TripDetailOut)
async def create_trip_item(
    trip_id: Annotated[uuid.UUID, Path()],
    day_id: Annotated[uuid.UUID, Path()],
    body: ItemCreateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    osrm: OsrmClient = Depends(get_osrm_client),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Add a stop to a day and recompute travel times and route."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await add_item(db, trip, day_id, body, osrm)
    loaded, role = await get_trip_for(db, profile.id, trip.id, need="view", load_details=True)
    return await _to_detail_out(db, loaded, role, today)


@router.patch("/{trip_id}/items/{item_id}", response_model=TripDetailOut)
async def patch_trip_item(
    trip_id: Annotated[uuid.UUID, Path()],
    item_id: Annotated[uuid.UUID, Path()],
    body: ItemUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Update editable stop fields (time, duration, notes, cost, name)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await update_item(db, trip, item_id, body)
    loaded, role = await get_trip_for(db, profile.id, trip.id, need="view", load_details=True)
    return await _to_detail_out(db, loaded, role, today)


@router.delete("/{trip_id}/items/{item_id}", response_model=TripDetailOut)
async def remove_trip_item(
    trip_id: Annotated[uuid.UUID, Path()],
    item_id: Annotated[uuid.UUID, Path()],
    base_updated_at: Annotated[datetime, Query()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    osrm: OsrmClient = Depends(get_osrm_client),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Delete a stop from a day, renumber remaining items, and recompute routing."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await delete_item(db, trip, item_id, base_updated_at, osrm)
    loaded, role = await get_trip_for(db, profile.id, trip.id, need="view", load_details=True)
    return await _to_detail_out(db, loaded, role, today)


@router.put("/{trip_id}/days/{day_id}/order", response_model=TripDetailOut)
async def reorder_trip_day(
    trip_id: Annotated[uuid.UUID, Path()],
    day_id: Annotated[uuid.UUID, Path()],
    body: DayOrderIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    osrm: OsrmClient = Depends(get_osrm_client),
    today: date = Depends(get_today_date),
) -> TripDetailOut:
    """Set the ordered list of stops for a day (supporting cross-day moves)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await set_day_order(db, trip, day_id, body, osrm)
    loaded, role = await get_trip_for(db, profile.id, trip.id, need="view", load_details=True)
    return await _to_detail_out(db, loaded, role, today)
