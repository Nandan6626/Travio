from datetime import datetime, timezone
import re
from typing import Any
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.travel_profile import TravelProfile
from app.schemas.travel_profile import TravelProfileIn

STOPS_PER_DAY: dict[str, tuple[int, int]] = {
    "relaxed": (2, 3),
    "balanced": (3, 4),
    "normal": (3, 4),
    "packed": (5, 6),
}

INTEREST_TO_CATEGORIES: dict[str, tuple[str, ...]] = {
    "food": ("food",),
    "sights": ("sights",),
    "nature": ("nature",),
    "temples": ("temples",),
    "shopping": ("shopping",),
    "culture": ("sights", "temples"),
    "adventure": ("nature",),
    "nightlife": ("food",),
}

_PACE_LABELS = {
    "relaxed": "Relaxed",
    "balanced": "Balanced",
    "packed": "Packed",
}
_INTEREST_LABELS = {
    "food": "Foodie",
    "sights": "Sightseeing",
    "nature": "Nature",
    "temples": "Temples",
    "shopping": "Shopping",
    "nightlife": "Nightlife",
    "adventure": "Adventure",
    "culture": "Culture",
}
_BUDGET_LABELS = {
    "budget": "Budget",
    "mid": "Mid-range",
    "premium": "Premium",
}
_FOOD_LABELS = {
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "jain": "Jain",
    "non_veg_lover": "Non-veg lover",
}

_URL_RE = re.compile(r"(?:https?://|www\.|[a-z0-9-]+\.(?:com|org|net|in|io|co)\b)", re.IGNORECASE)


def resolve_stops_range(pace: str | None) -> tuple[int, int]:
    """Return the (min, max) stops-per-day range for a pace key."""
    key = (pace or "balanced").strip().lower()
    return STOPS_PER_DAY.get(key, (3, 4))


def map_interests_to_categories(interests: list[str] | None) -> list[str]:
    """Translate user interest choices into Geoapify/Explore categories (order preserved)."""
    if not interests:
        return ["sights", "food"]
    mapped: list[str] = []
    for raw in interests:
        for cat in INTEREST_TO_CATEGORIES.get(str(raw).strip().lower(), ()):
            if cat not in mapped:
                mapped.append(cat)
    return mapped or ["sights", "food"]


def to_planner_profile(row: TravelProfile | None) -> dict[str, Any] | None:
    """Convert a TravelProfile ORM row into a compact dict for PlanRequest."""
    if row is None:
        return None
    return {
        "pace": row.pace,
        "interests": list(row.interests or []),
        "budget_level": row.budget_level,
        "food_pref": row.food_pref,
        "travel_with": row.travel_with,
        "avoid": list(row.avoid or []),
    }


def describe(profile: dict[str, Any] | TravelProfile | None) -> str:
    """Return a concise summary string like 'Relaxed · Foodie · Mid-range · Vegetarian'."""
    if profile is None:
        return ""
    if isinstance(profile, TravelProfile):
        data = to_planner_profile(profile) or {}
    else:
        data = profile

    parts: list[str] = []
    pace = str(data.get("pace") or "").lower()
    if pace in _PACE_LABELS:
        parts.append(_PACE_LABELS[pace])

    interests = data.get("interests") or []
    if interests:
        first_int = str(interests[0]).lower()
        parts.append(_INTEREST_LABELS.get(first_int, first_int.capitalize()))

    budget_level = str(data.get("budget_level") or "").lower()
    if budget_level in _BUDGET_LABELS:
        parts.append(_BUDGET_LABELS[budget_level])

    food_pref = str(data.get("food_pref") or "").lower()
    if food_pref in _FOOD_LABELS:
        parts.append(_FOOD_LABELS[food_pref])

    return " · ".join(parts)


def extract_planned_for(snapshot: dict[str, Any] | None) -> str | None:
    """Read the 'Planned for: ...' assumption line from an itinerary snapshot."""
    if not isinstance(snapshot, dict):
        return None
    assumptions = snapshot.get("assumptions")
    if not isinstance(assumptions, list):
        return None
    prefix = "Planned for:"
    for line in assumptions:
        if isinstance(line, str) and line.startswith(prefix):
            val = line[len(prefix):].strip()
            return val or None
    return None


def sanitize_why(text: str | None) -> str | None:
    """Return clean stop rationale <= 160 chars, dropping URLs or over-long strings."""
    if not isinstance(text, str):
        return None
    cleaned = " ".join(text.strip().split())
    if not cleaned or len(cleaned) > 160:
        return None
    if _URL_RE.search(cleaned):
        return None
    return cleaned


async def get_travel_profile_or_none(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> TravelProfile | None:
    return await db.get(TravelProfile, user_id)


async def upsert_travel_profile(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: TravelProfileIn,
) -> TravelProfile:
    now = datetime.now(timezone.utc)
    row = await db.get(TravelProfile, user_id)
    if row is None:
        row = TravelProfile(
            user_id=user_id,
            pace=payload.pace,
            interests=list(payload.interests),
            budget_level=payload.budget_level,
            food_pref=payload.food_pref,
            travel_with=payload.travel_with,
            avoid=list(payload.avoid),
            completed_at=now,
            updated_at=now,
        )
        db.add(row)
    else:
        row.pace = payload.pace
        row.interests = list(payload.interests)
        row.budget_level = payload.budget_level
        row.food_pref = payload.food_pref
        row.travel_with = payload.travel_with
        row.avoid = list(payload.avoid)
        if row.completed_at is None:
            row.completed_at = now
        row.updated_at = now

    await db.commit()
    await db.refresh(row)
    return row


async def delete_travel_profile(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> None:
    row = await db.get(TravelProfile, user_id)
    if row is not None:
        await db.delete(row)
        await db.commit()
