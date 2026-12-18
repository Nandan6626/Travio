from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, Path, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.invite import MemberListOut, MemberOut, MemberRoleIn
from app.services.members import change_member_role, list_members, remove_member

router = APIRouter(prefix="/trips", tags=["members"])


@router.get("/{trip_id}/members", response_model=MemberListOut)
async def get_trip_members(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> MemberListOut:
    """List trip members without exposing emails (any member)."""
    response.headers["Cache-Control"] = "no-store"
    items = await list_members(db, trip_id, profile.id)
    return MemberListOut(items=items)


@router.patch("/{trip_id}/members/{user_id}", response_model=MemberOut)
async def patch_trip_member_role(
    trip_id: Annotated[uuid.UUID, Path()],
    user_id: Annotated[uuid.UUID, Path()],
    body: MemberRoleIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> MemberOut:
    """Change a member's role (OWNER only)."""
    return await change_member_role(db, trip_id, profile.id, user_id, body.role)


@router.delete(
    "/{trip_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_trip_member(
    trip_id: Annotated[uuid.UUID, Path()],
    user_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Remove a member (OWNER) or leave a trip (self, non-owner)."""
    await remove_member(db, trip_id, profile.id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
