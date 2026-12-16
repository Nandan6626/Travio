from datetime import timedelta
from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile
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
    TripUpdateIn,
)
from app.services.trips.access import get_trip_for, list_trips_for
from app.services.trips.repository import create_trip, delete_trip, update_trip

router = APIRouter(prefix="/trips", tags=["trips"])


def _compute_end_date(trip: Trip):
    if trip.start_date is None:
        return None
    if trip.num_days <= 1:
        return trip.start_date
    return trip.start_date + timedelta(days=trip.num_days - 1)


def _to_detail_out(trip: Trip, role: str) -> TripDetailOut:
    days_sorted = sorted(trip.days, key=lambda d: d.day_number)
    day_count = len(days_sorted)
    stop_count = sum(len(d.items) for d in days_sorted)
    return TripDetailOut(
        id=trip.id,
        title=trip.title,
        destination_name=trip.destination_name,
        start_date=trip.start_date,
        end_date=_compute_end_date(trip),
        num_days=trip.num_days,
        travelers=trip.travelers,
        my_role=role,
        day_count=day_count,
        stop_count=stop_count,
        updated_at=trip.updated_at,
        currency=trip.currency,
        budget=trip.budget,
        destination_lat=trip.destination_lat,
        destination_lon=trip.destination_lon,
        source_session_id=trip.source_session_id,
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
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> TripListOut:
    """List trips where the current user is a member, newest updated first."""
    rows, has_more = await list_trips_for(db, profile.id, limit, offset)
    return TripListOut(
        items=[
            TripSummaryOut(
                id=trip.id,
                title=trip.title,
                destination_name=trip.destination_name,
                start_date=trip.start_date,
                end_date=_compute_end_date(trip),
                num_days=trip.num_days,
                travelers=trip.travelers,
                my_role=role,
                day_count=day_count,
                stop_count=stop_count,
                updated_at=trip.updated_at,
            )
            for trip, role, day_count, stop_count in rows
        ],
        limit=limit,
        offset=offset,
        has_more=has_more,
    )


@router.post("", response_model=TripDetailOut, status_code=status.HTTP_201_CREATED)
async def create_new_trip(
    body: TripCreateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> TripDetailOut:
    """Create an empty trip owned by the signed-in user."""
    trip = await create_trip(db, profile.id, body)
    loaded_trip, role = await get_trip_for(
        db, profile.id, trip.id, need="view", load_details=True
    )
    return _to_detail_out(loaded_trip, role)


@router.get("/{trip_id}", response_model=TripDetailOut)
async def get_trip_detail(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> TripDetailOut:
    """Fetch a single trip with ordered days and items if the user is a member."""
    response.headers["Cache-Control"] = "no-store"
    trip, role = await get_trip_for(
        db, profile.id, trip_id, need="view", load_details=True
    )
    return _to_detail_out(trip, role)


@router.patch("/{trip_id}", response_model=TripDetailOut)
async def patch_trip(
    trip_id: Annotated[uuid.UUID, Path()],
    body: TripUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> TripDetailOut:
    """Update trip title, start_date, or travelers (OWNER or EDITOR)."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await update_trip(db, trip, body)
    loaded_trip, role = await get_trip_for(
        db, profile.id, trip.id, need="view", load_details=True
    )
    return _to_detail_out(loaded_trip, role)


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
