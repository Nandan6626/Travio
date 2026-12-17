from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile
from app.core.config import get_settings
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.saved_place import (
    CollectionCountOut,
    CollectionsOut,
    SavedCategory,
    SavedListOut,
    SavedLookupIn,
    SavedLookupOut,
    SavedPlaceIn,
    SavedPlaceOut,
    SavedPlaceUpdateIn,
)
from app.services.saved_places import (
    delete_saved_place_by_id,
    delete_saved_place_by_key,
    get_collections,
    list_saved_places,
    lookup_saved_keys,
    save_or_upsert_place,
    update_saved_place,
)

router = APIRouter(prefix="/me/saved-places", tags=["saved"])


@router.get("", response_model=SavedListOut)
async def read_saved_places(
    response: Response,
    city: Annotated[str | None, Query(max_length=120)] = None,
    collection: Annotated[str | None, Query(max_length=60)] = None,
    category: Annotated[SavedCategory | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=5000)] = 0,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SavedListOut:
    """List the caller's saved places newest first with optional filters."""
    response.headers["Cache-Control"] = "no-store"
    items, has_more = await list_saved_places(
        db,
        profile.id,
        city=city,
        collection=collection,
        category=category,
        limit=limit,
        offset=offset,
    )
    return SavedListOut(
        items=[SavedPlaceOut.model_validate(item) for item in items],
        has_more=has_more,
    )


@router.post("", response_model=SavedPlaceOut, status_code=status.HTTP_201_CREATED)
async def save_place(
    body: SavedPlaceIn,
    response: Response,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SavedPlaceOut:
    """Save a place snapshot idempotently for the caller (201 new, 200 existing)."""
    row, created = await save_or_upsert_place(db, profile.id, body, get_settings())
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return SavedPlaceOut.model_validate(row)


@router.get("/collections", response_model=CollectionsOut)
async def read_saved_collections(
    response: Response,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> CollectionsOut:
    """List the caller's collection counts plus total saved places."""
    response.headers["Cache-Control"] = "no-store"
    cols, total = await get_collections(db, profile.id)
    return CollectionsOut(
        collections=[CollectionCountOut(**c) for c in cols],
        all=total,
    )


@router.post("/lookup", response_model=SavedLookupOut)
async def lookup_saved(
    body: SavedLookupIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SavedLookupOut:
    """Check which of up to 200 place_keys are currently saved by the caller."""
    found = await lookup_saved_keys(db, profile.id, body.place_keys)
    return SavedLookupOut(saved=found)


@router.patch("/{saved_id}", response_model=SavedPlaceOut)
async def patch_saved_place(
    saved_id: Annotated[uuid.UUID, Path()],
    body: SavedPlaceUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SavedPlaceOut:
    """Update collection or personal note on one of the caller's saved places."""
    row = await update_saved_place(db, profile.id, saved_id, body)
    return SavedPlaceOut.model_validate(row)


@router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_saved_by_id(
    saved_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Remove a saved place by row ID."""
    await delete_saved_place_by_id(db, profile.id, saved_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def remove_saved_by_key(
    place_key: Annotated[str, Query(min_length=3, max_length=80)],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Remove a saved place by place_key (used for heart toggle)."""
    await delete_saved_place_by_key(db, profile.id, place_key)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
