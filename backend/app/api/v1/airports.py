from typing import Annotated
from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_claims
from app.schemas.travel import AirportListOut, NearestAirportListOut
from app.services.airports import nearest_airports, search_airports

router = APIRouter(prefix="/airports", tags=["airports"])


@router.get("", response_model=AirportListOut)
async def list_airports(
    q: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    _claims: dict = Depends(get_current_claims),
) -> AirportListOut:
    """List or search bundled Indian airports by IATA code, city, name, state, or keyword."""
    return AirportListOut(items=search_airports(q, limit=limit))


@router.get("/nearest", response_model=NearestAirportListOut)
async def get_nearest_airports(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    limit: Annotated[int, Query(ge=1, le=10)] = 3,
    _claims: dict = Depends(get_current_claims),
) -> NearestAirportListOut:
    """Return the nearest bundled Indian airports sorted by great-circle distance."""
    return NearestAirportListOut(items=nearest_airports(lat, lon, limit=limit))
