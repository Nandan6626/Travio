from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.profile import ProfileOut, ProfileUpdate

router = APIRouter()


@router.get("/me", response_model=ProfileOut, tags=["me"])
async def read_me(current_profile: Profile = Depends(get_current_profile)):
    """Return the authenticated user's profile."""
    return current_profile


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

    return current_profile
