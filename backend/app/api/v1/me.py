from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile
from app.core.errors import AppError
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.profile import ProfileOut, ProfileUpdate
from app.schemas.travel_profile import TravelProfileIn, TravelProfileOut
from app.services.travel_profile import (
    delete_travel_profile,
    get_travel_profile_or_none,
    upsert_travel_profile,
)

router = APIRouter()


async def _serialize_me(db: AsyncSession, profile: Profile) -> ProfileOut:
    tp = await get_travel_profile_or_none(db, profile.id)
    return ProfileOut(
        id=profile.id,
        email=profile.email,
        display_name=profile.display_name,
        avatar_url=profile.avatar_url,
        home_city=profile.home_city,
        currency=profile.currency,
        onboarding_done=tp is not None,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.get("/me", response_model=ProfileOut, tags=["me"])
async def read_me(
    current_profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Return the authenticated user's profile and onboarding completion flag."""
    return await _serialize_me(db, current_profile)


@router.patch("/me", response_model=ProfileOut, tags=["me"])
async def update_me(
    payload: ProfileUpdate,
    current_profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Update allowed profile fields for the authenticated user."""
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(current_profile, field, value)

    if updates:
        await db.commit()
        await db.refresh(current_profile)

    return await _serialize_me(db, current_profile)


@router.get("/me/travel-profile", response_model=TravelProfileOut, tags=["me"])
async def read_my_travel_profile(
    current_profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Return the signed-in user's travel preferences quiz answers."""
    tp = await get_travel_profile_or_none(db, current_profile.id)
    if tp is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="no_profile",
            detail="No travel style yet",
        )
    return tp


@router.put("/me/travel-profile", response_model=TravelProfileOut, tags=["me"])
async def put_my_travel_profile(
    payload: TravelProfileIn,
    current_profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
):
    """Save or update the signed-in user's travel style preferences."""
    return await upsert_travel_profile(db, current_profile.id, payload)


@router.delete(
    "/me/travel-profile",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["me"],
)
async def remove_my_travel_profile(
    current_profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Clear the signed-in user's travel style so they can retake the quiz."""
    await delete_travel_profile(db, current_profile.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
