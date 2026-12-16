from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from pydantic import AfterValidator

from app.api.deps import (
    get_current_claims,
    get_geoapify_client,
    get_places_limiter,
)
from app.core.config import get_settings
from app.schemas.place import Category, PlaceDetailOut, PlaceSearchOut
from app.services.geoapify import (
    GeoapifyClient,
    GeoapifyNotConfigured,
    GeoapifyUnavailable,
)
from app.services.rate_limit import SlidingWindowLimiter

router = APIRouter(prefix="/places", tags=["places"])


def _validate_city(value: str) -> str:
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < 2 or len(cleaned) > 80:
        raise ValueError("Enter a city name between 2 and 80 characters")
    if not all(ch.isalpha() or ch in {" ", ".", "-", "'"} for ch in cleaned):
        raise ValueError("City name contains unsupported characters")
    return cleaned


async def _enforce_rate_limit(claims: dict, limiter: SlidingWindowLimiter) -> None:
    settings = get_settings()
    user_key = str(claims.get("sub", ""))
    allowed, retry_after = await limiter.check(
        user_key,
        limit=settings.places_rate_limit_per_minute,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many searches. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )


def _require_geoapify_key() -> None:
    if not get_settings().geoapify_api_key.strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Place search is not set up",
        )


@router.get("/search", response_model=PlaceSearchOut)
async def search_places(
    response: Response,
    city: Annotated[str, Query(), AfterValidator(_validate_city)],
    category: Annotated[Category, Query()] = Category.food,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=500)] = 0,
    claims: dict = Depends(get_current_claims),
    limiter: SlidingWindowLimiter = Depends(get_places_limiter),
    geoapify: GeoapifyClient = Depends(get_geoapify_client),
):
    """Search places in a city by Travio category."""
    await _enforce_rate_limit(claims, limiter)
    _require_geoapify_key()

    try:
        resolved_city = await geoapify.geocode_city(city)
        if resolved_city is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="City not found",
            )
        results, has_more = await geoapify.search_places(
            resolved_city.place_id,
            category,
            limit,
            offset,
        )
    except GeoapifyNotConfigured as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Place search is not set up",
        ) from exc
    except GeoapifyUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Place search is busy. Please try again.",
        ) from exc

    response.headers["Cache-Control"] = "private, max-age=300"
    return PlaceSearchOut(
        city=resolved_city,
        category=category,
        results=results,
        limit=limit,
        offset=offset,
        has_more=has_more,
    )


@router.get("/{place_id}", response_model=PlaceDetailOut)
async def get_place_details(
    response: Response,
    place_id: Annotated[str, Path(min_length=10, max_length=600, pattern=r"^[A-Za-z0-9]+$")],
    claims: dict = Depends(get_current_claims),
    limiter: SlidingWindowLimiter = Depends(get_places_limiter),
    geoapify: GeoapifyClient = Depends(get_geoapify_client),
):
    """Fetch details for a single Geoapify place_id."""
    await _enforce_rate_limit(claims, limiter)
    _require_geoapify_key()

    try:
        detail = await geoapify.place_details(place_id)
    except GeoapifyNotConfigured as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Place search is not set up",
        ) from exc
    except GeoapifyUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Place search is busy. Please try again.",
        ) from exc

    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Place not found",
        )

    response.headers["Cache-Control"] = "private, max-age=300"
    return detail
