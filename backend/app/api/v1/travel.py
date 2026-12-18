from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, HTTPException, Path, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_claims,
    get_current_profile,
    get_duffel_client,
    get_flight_search_limiter,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.travel import (
    FlightSaveIn,
    FlightSearchIn,
    FlightSearchOut,
    TripFlightOut,
    TripStayCreateIn,
    TripStayOut,
    TripStayUpdateIn,
    TripTravelOut,
)
from app.services.duffel import (
    DuffelBadRequest,
    DuffelClient,
    DuffelNotConfigured,
    DuffelUnavailable,
)
from app.services.rate_limit import SlidingWindowLimiter
from app.services.trips.access import get_trip_for
from app.services.trips.travel import (
    create_stay,
    delete_stay,
    delete_trip_flight,
    get_trip_travel,
    refresh_trip_flight,
    save_flight_to_trip,
    update_stay,
)

router = APIRouter(prefix="/trips", tags=["travel"])


async def _enforce_flight_rate_limit(
    claims: dict,
    limiter: SlidingWindowLimiter,
) -> None:
    settings = get_settings()
    user_key = str(claims.get("sub", ""))
    allowed, retry_after = await limiter.check(
        user_key,
        limit=settings.flight_search_rate_limit_per_minute,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many flight searches. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )


def _handle_duffel_error(exc: Exception) -> HTTPException:
    if isinstance(exc, DuffelNotConfigured):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Flight search is not set up",
        )
    if isinstance(exc, DuffelBadRequest):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.reason,
        )
    if isinstance(exc, DuffelUnavailable):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.reason,
        )
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Flight search failed",
    )


@router.get("/{trip_id}/travel", response_model=TripTravelOut)
async def read_trip_travel(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> TripTravelOut:
    """List saved flights and stays for a trip (view access)."""
    response.headers["Cache-Control"] = "no-store"
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="view")
    return await get_trip_travel(db, trip, get_settings())


@router.post("/{trip_id}/flights/search", response_model=FlightSearchOut)
async def search_trip_flights(
    trip_id: Annotated[uuid.UUID, Path()],
    body: FlightSearchIn,
    claims: dict = Depends(get_current_claims),
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_flight_search_limiter),
    duffel: DuffelClient = Depends(get_duffel_client),
) -> FlightSearchOut:
    """Search test-mode flight offers for a trip without creating bookings (EDITOR/OWNER)."""
    await _enforce_flight_rate_limit(claims, limiter)
    await get_trip_for(db, profile.id, trip_id, need="edit")

    try:
        offers = await duffel.search_offers(
            body.origin,
            body.destination,
            body.departure_date,
            body.return_date,
            adults=body.adults,
            cabin_class=body.cabin_class,
        )
    except (DuffelNotConfigured, DuffelBadRequest, DuffelUnavailable) as exc:
        raise _handle_duffel_error(exc) from exc

    settings = get_settings()
    return FlightSearchOut(
        live_mode=any(o.live_mode for o in offers),
        test_mode=not settings.duffel_allow_live,
        offers=offers,
    )


@router.post(
    "/{trip_id}/flights",
    response_model=TripFlightOut,
    status_code=status.HTTP_201_CREATED,
)
async def save_trip_flight(
    trip_id: Annotated[uuid.UUID, Path()],
    body: FlightSaveIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    duffel: DuffelClient = Depends(get_duffel_client),
) -> TripFlightOut:
    """Save a Duffel offer to a trip after re-fetching price/expiry server-side."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    try:
        return await save_flight_to_trip(db, trip, body.offer_id, duffel)
    except (DuffelNotConfigured, DuffelBadRequest, DuffelUnavailable) as exc:
        raise _handle_duffel_error(exc) from exc


@router.post("/{trip_id}/flights/{flight_id}/refresh", response_model=TripFlightOut)
async def refresh_saved_flight(
    trip_id: Annotated[uuid.UUID, Path()],
    flight_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    duffel: DuffelClient = Depends(get_duffel_client),
) -> TripFlightOut:
    """Re-check a saved flight offer with Duffel to refresh expiry and price."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    try:
        return await refresh_trip_flight(db, trip, flight_id, duffel)
    except (DuffelNotConfigured, DuffelBadRequest, DuffelUnavailable) as exc:
        raise _handle_duffel_error(exc) from exc


@router.delete(
    "/{trip_id}/flights/{flight_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_saved_flight(
    trip_id: Annotated[uuid.UUID, Path()],
    flight_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Remove a saved flight offer from a trip."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await delete_trip_flight(db, trip, flight_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{trip_id}/stays",
    response_model=TripStayOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_trip_stay(
    trip_id: Annotated[uuid.UUID, Path()],
    body: TripStayCreateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> TripStayOut:
    """Save a stay / accommodation to a trip."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    return await create_stay(db, trip, body)


@router.patch("/{trip_id}/stays/{stay_id}", response_model=TripStayOut)
async def patch_trip_stay(
    trip_id: Annotated[uuid.UUID, Path()],
    stay_id: Annotated[uuid.UUID, Path()],
    body: TripStayUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> TripStayOut:
    """Update a stay entry inside a trip."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    return await update_stay(db, trip, stay_id, body)


@router.delete(
    "/{trip_id}/stays/{stay_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_trip_stay(
    trip_id: Annotated[uuid.UUID, Path()],
    stay_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a stay entry from a trip."""
    trip, _ = await get_trip_for(db, profile.id, trip_id, need="edit")
    await delete_stay(db, trip, stay_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
