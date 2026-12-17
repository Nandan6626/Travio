from datetime import datetime, timedelta, timezone
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.models.travel import TripFlight, TripStay
from app.models.trip import Trip
from app.schemas.travel import (
    FlightConditionsOut,
    FlightSliceOut,
    TripFlightOut,
    TripStayCreateIn,
    TripStayOut,
    TripStayUpdateIn,
    TripTravelOut,
)
from app.services.duffel import (
    DuffelClient,
    DuffelOfferGone,
    ensure_utc,
    is_duffel_token_live_rejected,
)
from app.services.trips.editing import _touch_trip


def _flight_to_out(row: TripFlight, *, now: datetime | None = None) -> TripFlightOut:
    current = ensure_utc(now or datetime.now(timezone.utc))
    exp = ensure_utc(row.expires_at)
    expired = (not row.available) or (exp <= current)
    snap = row.snapshot_json or {}
    slices = [FlightSliceOut.model_validate(s) for s in snap.get("slices") or []]
    conditions = FlightConditionsOut.model_validate(snap.get("conditions") or {})
    return TripFlightOut(
        id=row.id,
        trip_id=row.trip_id,
        offer_id=row.offer_id,
        live_mode=row.live_mode,
        owner_name=row.owner_name,
        owner_iata=row.owner_iata,
        total_amount=row.total_amount,
        total_currency=row.total_currency,
        expires_at=row.expires_at,
        last_checked_at=row.last_checked_at,
        expired=expired,
        available=row.available,
        slices=slices,
        conditions=conditions,
        departure_at=row.departure_at,
        return_at=row.return_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _stay_to_out(row: TripStay) -> TripStayOut:
    nights = max(1, (row.check_out - row.check_in).days)
    return TripStayOut(
        id=row.id,
        trip_id=row.trip_id,
        name=row.name,
        address=row.address,
        place_id=row.place_id,
        lat=row.lat,
        lon=row.lon,
        check_in=row.check_in,
        check_out=row.check_out,
        nights=nights,
        price_total=row.price_total,
        currency=row.currency,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _build_date_warnings(
    trip: Trip,
    flights: list[TripFlightOut],
    stays: list[TripStayOut],
) -> list[str]:
    if trip.start_date is None or trip.num_days < 1:
        return []
    trip_start = trip.start_date
    trip_end = trip.start_date + timedelta(days=trip.num_days - 1)
    warnings: list[str] = []

    for flight in flights:
        if flight.departure_at is not None:
            dep_date = ensure_utc(flight.departure_at).date()
            if dep_date < trip_start or dep_date > trip_end:
                warnings.append(
                    f"Flight {flight.owner_name} departs {dep_date.isoformat()}, "
                    f"outside trip dates ({trip_start.isoformat()} to {trip_end.isoformat()})."
                )
        if flight.return_at is not None:
            ret_date = ensure_utc(flight.return_at).date()
            if ret_date < trip_start or ret_date > trip_end:
                warnings.append(
                    f"Return flight {flight.owner_name} departs {ret_date.isoformat()}, "
                    f"outside trip dates ({trip_start.isoformat()} to {trip_end.isoformat()})."
                )

    for stay in stays:
        if stay.check_in < trip_start or stay.check_out > trip_end:
            warnings.append(
                f"Stay '{stay.name}' ({stay.check_in.isoformat()} to {stay.check_out.isoformat()}) "
                f"extends outside trip dates ({trip_start.isoformat()} to {trip_end.isoformat()})."
            )

    return warnings


async def get_trip_travel(
    db: AsyncSession,
    trip: Trip,
    settings: Settings,
) -> TripTravelOut:
    """Return saved flights, stays, and date/config status for a trip."""
    flight_rows = (
        await db.execute(
            select(TripFlight)
            .where(TripFlight.trip_id == trip.id)
            .order_by(TripFlight.created_at.desc())
        )
    ).scalars().all()
    stay_rows = (
        await db.execute(
            select(TripStay)
            .where(TripStay.trip_id == trip.id)
            .order_by(TripStay.check_in.asc(), TripStay.created_at.asc())
        )
    ).scalars().all()

    now = datetime.now(timezone.utc)
    flights = [_flight_to_out(r, now=now) for r in flight_rows]
    stays = [_stay_to_out(r) for r in stay_rows]
    duffel_configured = bool(settings.duffel_api_key.strip()) and not is_duffel_token_live_rejected(settings)

    return TripTravelOut(
        trip_id=trip.id,
        test_mode=not settings.duffel_allow_live,
        duffel_configured=duffel_configured,
        flights=flights,
        stays=stays,
        warnings=_build_date_warnings(trip, flights, stays),
    )


async def save_flight_to_trip(
    db: AsyncSession,
    trip: Trip,
    offer_id: str,
    duffel: DuffelClient,
) -> TripFlightOut:
    """Re-fetch a Duffel offer server-side and save it onto the trip."""
    existing = (
        await db.execute(
            select(TripFlight.id).where(
                TripFlight.trip_id == trip.id,
                TripFlight.offer_id == offer_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="duplicate_offer",
            detail="This flight offer is already saved to this trip.",
        )

    try:
        offer = await duffel.get_offer(offer_id)
    except DuffelOfferGone as exc:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="offer_expired",
            detail=exc.reason,
        ) from exc

    if offer.expired:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="offer_expired",
            detail="This flight offer has expired. Please search again for fresh fares.",
        )

    now = datetime.now(timezone.utc)
    departure_at = offer.slices[0].departure_at if offer.slices else None
    return_at = offer.slices[-1].departure_at if len(offer.slices) > 1 else None

    row = TripFlight(
        trip_id=trip.id,
        offer_id=offer.offer_id,
        live_mode=offer.live_mode,
        owner_name=offer.owner_name,
        owner_iata=offer.owner_iata,
        total_amount=offer.total_amount,
        total_currency=offer.total_currency,
        expires_at=ensure_utc(offer.expires_at),
        last_checked_at=now,
        available=True,
        departure_at=departure_at,
        return_at=return_at,
        snapshot_json=offer.model_dump(mode="json"),
        updated_at=now,
    )
    db.add(row)
    _touch_trip(trip)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="duplicate_offer",
            detail="This flight offer is already saved to this trip.",
        ) from exc

    await db.refresh(row)
    return _flight_to_out(row, now=now)


async def refresh_trip_flight(
    db: AsyncSession,
    trip: Trip,
    flight_id: uuid.UUID,
    duffel: DuffelClient,
) -> TripFlightOut:
    """Re-check a saved flight offer with Duffel and update its price/expiry."""
    row = (
        await db.execute(
            select(TripFlight).where(
                TripFlight.id == flight_id,
                TripFlight.trip_id == trip.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved flight not found",
        )

    now = datetime.now(timezone.utc)
    try:
        offer = await duffel.get_offer(row.offer_id)
    except DuffelOfferGone:
        row.available = False
        row.last_checked_at = now
        row.updated_at = now
        _touch_trip(trip)
        await db.commit()
        await db.refresh(row)
        return _flight_to_out(row, now=now)

    row.live_mode = offer.live_mode
    row.owner_name = offer.owner_name
    row.owner_iata = offer.owner_iata
    row.total_amount = offer.total_amount
    row.total_currency = offer.total_currency
    row.expires_at = ensure_utc(offer.expires_at)
    row.last_checked_at = now
    row.available = not offer.expired
    row.departure_at = offer.slices[0].departure_at if offer.slices else None
    row.return_at = offer.slices[-1].departure_at if len(offer.slices) > 1 else None
    row.snapshot_json = offer.model_dump(mode="json")
    row.updated_at = now
    _touch_trip(trip)
    await db.commit()
    await db.refresh(row)
    return _flight_to_out(row, now=now)


async def delete_trip_flight(
    db: AsyncSession,
    trip: Trip,
    flight_id: uuid.UUID,
) -> None:
    """Remove a saved flight offer from a trip."""
    row = (
        await db.execute(
            select(TripFlight).where(
                TripFlight.id == flight_id,
                TripFlight.trip_id == trip.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved flight not found",
        )
    await db.delete(row)
    _touch_trip(trip)
    await db.commit()


async def create_stay(
    db: AsyncSession,
    trip: Trip,
    body: TripStayCreateIn,
) -> TripStayOut:
    """Add a stay / hotel entry to a trip."""
    now = datetime.now(timezone.utc)
    row = TripStay(
        trip_id=trip.id,
        name=body.name,
        address=body.address,
        place_id=body.place_id,
        lat=body.lat,
        lon=body.lon,
        check_in=body.check_in,
        check_out=body.check_out,
        price_total=body.price_total,
        currency=body.currency,
        notes=body.notes,
        updated_at=now,
    )
    db.add(row)
    _touch_trip(trip)
    await db.commit()
    await db.refresh(row)
    return _stay_to_out(row)


async def update_stay(
    db: AsyncSession,
    trip: Trip,
    stay_id: uuid.UUID,
    body: TripStayUpdateIn,
) -> TripStayOut:
    """Update an existing stay entry inside a trip."""
    row = (
        await db.execute(
            select(TripStay).where(
                TripStay.id == stay_id,
                TripStay.trip_id == trip.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stay not found",
        )

    fields = body.model_fields_set
    if "name" in fields:
        if not body.name:
            raise HTTPException(status_code=422, detail="Stay name is required")
        row.name = body.name
    if "address" in fields:
        row.address = body.address
    if "place_id" in fields:
        row.place_id = body.place_id
    if "lat" in fields:
        row.lat = body.lat
    if "lon" in fields:
        row.lon = body.lon
    if "check_in" in fields:
        if body.check_in is None:
            raise HTTPException(status_code=422, detail="Check-in date is required")
        row.check_in = body.check_in
    if "check_out" in fields:
        if body.check_out is None:
            raise HTTPException(status_code=422, detail="Check-out date is required")
        row.check_out = body.check_out
    if "price_total" in fields:
        row.price_total = body.price_total
    if "currency" in fields:
        if not body.currency:
            raise HTTPException(status_code=422, detail="Currency is required")
        row.currency = body.currency
    if "notes" in fields:
        row.notes = body.notes

    if row.check_out <= row.check_in:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Check-out date must be after check-in date",
        )
    if (row.lat is None) != (row.lon is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide both lat and lon or neither",
        )

    row.updated_at = datetime.now(timezone.utc)
    _touch_trip(trip)
    await db.commit()
    await db.refresh(row)
    return _stay_to_out(row)


async def delete_stay(
    db: AsyncSession,
    trip: Trip,
    stay_id: uuid.UUID,
) -> None:
    """Delete a stay entry from a trip."""
    row = (
        await db.execute(
            select(TripStay).where(
                TripStay.id == stay_id,
                TripStay.trip_id == trip.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stay not found",
        )
    await db.delete(row)
    _touch_trip(trip)
    await db.commit()
