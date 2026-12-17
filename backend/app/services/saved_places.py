from datetime import datetime, timezone
from typing import Any
import uuid
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.models.saved_place import SavedPlace
from app.schemas.saved_place import SavedPlaceIn, SavedPlaceUpdateIn
from app.services.osrm import haversine_km


def compute_place_key(
    *,
    place_id: str | None,
    lat: float,
    lon: float,
    name: str,
) -> str:
    """Compute a deterministic place_key matching web/lib/saved.js."""
    if place_id and place_id.strip():
        return f"geo:{place_id.strip()[:76]}"
    lat_str = f"{float(lat):.5f}"
    lon_str = f"{float(lon):.5f}"
    if lat_str == "-0.00000":
        lat_str = "0.00000"
    if lon_str == "-0.00000":
        lon_str = "0.00000"
    norm_name = " ".join(name.strip().lower().split())[:30]
    return f"pt:{lat_str},{lon_str}:{norm_name}"


async def list_saved_places(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    city: str | None = None,
    collection: str | None = None,
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[SavedPlace], bool]:
    stmt = select(SavedPlace).where(SavedPlace.user_id == user_id)
    if city and city.strip():
        stmt = stmt.where(func.lower(SavedPlace.city) == city.strip().lower())
    if collection and collection.strip():
        stmt = stmt.where(SavedPlace.collection == collection.strip())
    if category and category.strip():
        stmt = stmt.where(SavedPlace.category == category.strip().lower())

    stmt = (
        stmt.order_by(SavedPlace.created_at.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    rows = list((await db.execute(stmt)).scalars().all())
    has_more = len(rows) > limit
    return rows[:limit], has_more


async def save_or_upsert_place(
    db: AsyncSession,
    user_id: uuid.UUID,
    body: SavedPlaceIn,
    settings: Settings,
) -> tuple[SavedPlace, bool]:
    """Save a place snapshot or update existing collection/note; returns (row, created)."""
    key = compute_place_key(
        place_id=body.place_id,
        lat=body.lat,
        lon=body.lon,
        name=body.name,
    )
    existing = (
        await db.execute(
            select(SavedPlace).where(
                SavedPlace.user_id == user_id,
                SavedPlace.place_key == key,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if existing is not None:
        changed = False
        fields = body.model_fields_set
        if "collection" in fields and body.collection is not None:
            existing.collection = body.collection
            changed = True
        if "note" in fields and body.note is not None:
            existing.note = body.note
            changed = True
        if changed:
            existing.updated_at = now
            await db.commit()
            await db.refresh(existing)
        return existing, False

    total_count = (
        await db.execute(
            select(func.count()).select_from(SavedPlace).where(SavedPlace.user_id == user_id)
        )
    ).scalar_one()
    if total_count >= settings.max_saved_places_per_user:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="too_many_saved",
            detail=f"You can save up to {settings.max_saved_places_per_user} places.",
        )

    row = SavedPlace(
        user_id=user_id,
        place_key=key,
        place_id=body.place_id,
        name=body.name,
        category=body.category,
        lat=float(body.lat),
        lon=float(body.lon),
        address=body.address,
        city=body.city,
        collection=body.collection,
        note=body.note,
        source=body.source,
        updated_at=now,
    )
    db.add(row)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = (
            await db.execute(
                select(SavedPlace).where(
                    SavedPlace.user_id == user_id,
                    SavedPlace.place_key == key,
                )
            )
        ).scalar_one()
        return existing, False

    await db.refresh(row)
    return row, True


async def update_saved_place(
    db: AsyncSession,
    user_id: uuid.UUID,
    saved_id: uuid.UUID,
    body: SavedPlaceUpdateIn,
) -> SavedPlace:
    row = (
        await db.execute(
            select(SavedPlace).where(
                SavedPlace.id == saved_id,
                SavedPlace.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved place not found",
        )

    fields = body.model_fields_set
    if "collection" in fields:
        row.collection = body.collection
    if "note" in fields:
        row.note = body.note

    row.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(row)
    return row


async def delete_saved_place_by_id(
    db: AsyncSession,
    user_id: uuid.UUID,
    saved_id: uuid.UUID,
) -> None:
    row = (
        await db.execute(
            select(SavedPlace).where(
                SavedPlace.id == saved_id,
                SavedPlace.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved place not found",
        )
    await db.delete(row)
    await db.commit()


async def delete_saved_place_by_key(
    db: AsyncSession,
    user_id: uuid.UUID,
    place_key: str,
) -> None:
    cleaned_key = place_key.strip()
    row = (
        await db.execute(
            select(SavedPlace).where(
                SavedPlace.user_id == user_id,
                SavedPlace.place_key == cleaned_key,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved place not found",
        )
    await db.delete(row)
    await db.commit()


async def get_collections(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> tuple[list[dict[str, Any]], int]:
    total = (
        await db.execute(
            select(func.count()).select_from(SavedPlace).where(SavedPlace.user_id == user_id)
        )
    ).scalar_one()
    rows = (
        await db.execute(
            select(SavedPlace.collection, func.count(SavedPlace.id))
            .where(
                SavedPlace.user_id == user_id,
                SavedPlace.collection.is_not(None),
                SavedPlace.collection != "",
            )
            .group_by(SavedPlace.collection)
            .order_by(func.count(SavedPlace.id).desc(), SavedPlace.collection.asc())
        )
    ).all()
    return [{"name": name, "count": count} for name, count in rows], total


async def lookup_saved_keys(
    db: AsyncSession,
    user_id: uuid.UUID,
    place_keys: list[str],
) -> dict[str, uuid.UUID]:
    if not place_keys:
        return {}
    rows = (
        await db.execute(
            select(SavedPlace.place_key, SavedPlace.id).where(
                SavedPlace.user_id == user_id,
                SavedPlace.place_key.in_(place_keys),
            )
        )
    ).all()
    return {key: sid for key, sid in rows}


def to_planner_saved_place(row: SavedPlace) -> dict[str, Any]:
    return {
        "place_key": row.place_key,
        "place_id": row.place_id,
        "name": row.name,
        "category": row.category,
        "lat": row.lat,
        "lon": row.lon,
        "address": row.address,
        "city": row.city,
        "note": row.note,
    }


def filter_saved_places_for_city(
    saved_places: list[dict[str, Any]] | None,
    city_name: str,
    city_lat: float,
    city_lon: float,
    *,
    max_items: int = 20,
) -> list[dict[str, Any]]:
    """Select caller's saved places matching destination city name OR <= 30 km from center."""
    if not saved_places:
        return []
    target_city = city_name.strip().lower()
    matched: list[dict[str, Any]] = []
    for item in saved_places:
        item_city = (item.get("city") or "").strip().lower()
        dist = haversine_km((city_lat, city_lon), (float(item["lat"]), float(item["lon"])))
        if (target_city and item_city == target_city) or dist <= 30.0:
            matched.append(item)
            if len(matched) >= max_items:
                break
    return matched


async def for_city(
    db: AsyncSession,
    user_id: uuid.UUID,
    city_name: str,
    lat: float,
    lon: float,
    *,
    max_items: int = 20,
) -> list[dict[str, Any]]:
    """Load and filter a user's saved places relevant to a destination city."""
    rows = (
        await db.execute(
            select(SavedPlace)
            .where(SavedPlace.user_id == user_id)
            .order_by(SavedPlace.created_at.desc())
        )
    ).scalars().all()
    return filter_saved_places_for_city(
        [to_planner_saved_place(r) for r in rows],
        city_name,
        lat,
        lon,
        max_items=max_items,
    )


SAVED_PLACES_PHRASES = (
    "saved places",
    "my saved",
    "my favourites",
    "my favorites",
    "places i saved",
    "my list",
)


def wants_saved_places(text: str | None) -> bool:
    """Return True if the user's prompt or message asks to include saved places."""
    if not text:
        return False
    lowered = text.lower()
    return any(phrase in lowered for phrase in SAVED_PLACES_PHRASES)


async def list_saved_places_for_planning(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Fetch serialized saved places owned by the caller for planner filtering."""
    rows = (
        await db.execute(
            select(SavedPlace)
            .where(SavedPlace.user_id == user_id)
            .order_by(SavedPlace.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [to_planner_saved_place(r) for r in rows]

