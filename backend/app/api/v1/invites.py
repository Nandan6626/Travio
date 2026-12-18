from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, Path, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile, get_invite_limiter
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.invite import (
    InviteAcceptOut,
    InviteCreateIn,
    InviteCreatedOut,
    InviteListOut,
    InvitePreviewOut,
    InviteTokenIn,
)
from app.services.invites import (
    accept_invite,
    create_invite,
    list_invites,
    preview_invite,
    revoke_invite,
)
from app.services.rate_limit import SlidingWindowLimiter

router = APIRouter(tags=["invites"])


async def _enforce_invite_rate_limit(
    user_id: uuid.UUID,
    limiter: SlidingWindowLimiter,
) -> None:
    settings = get_settings()
    allowed, _retry_after = await limiter.check(
        str(user_id),
        limit=settings.invite_rate_limit_per_minute,
    )
    if not allowed:
        raise AppError(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "rate_limited",
            "Too many tries. Wait a minute and try again.",
        )


@router.post(
    "/trips/{trip_id}/invites",
    response_model=InviteCreatedOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_trip_invite(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    body: InviteCreateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> InviteCreatedOut:
    """Create a shareable invite link for a trip (OWNER only)."""
    response.headers["Cache-Control"] = "no-store"
    return await create_invite(
        db,
        trip_id,
        profile.id,
        role=body.role,
        expires_in_days=body.expires_in_days,
        max_uses=body.max_uses,
        settings=get_settings(),
    )


@router.get("/trips/{trip_id}/invites", response_model=InviteListOut)
async def list_trip_invites(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> InviteListOut:
    """List invite links for a trip without exposing raw tokens (OWNER only)."""
    response.headers["Cache-Control"] = "no-store"
    items = await list_invites(db, trip_id, profile.id)
    return InviteListOut(items=items)


@router.delete(
    "/trips/{trip_id}/invites/{invite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_trip_invite(
    trip_id: Annotated[uuid.UUID, Path()],
    invite_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Revoke an active invite link (OWNER only)."""
    await revoke_invite(db, trip_id, profile.id, invite_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/invites/preview", response_model=InvitePreviewOut)
async def preview_trip_invite(
    response: Response,
    body: InviteTokenIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_invite_limiter),
) -> InvitePreviewOut:
    """Preview invite details from a token submitted in the JSON body."""
    response.headers["Cache-Control"] = "no-store"
    await _enforce_invite_rate_limit(profile.id, limiter)
    return await preview_invite(db, profile.id, body.token)


@router.post("/invites/accept", response_model=InviteAcceptOut)
async def accept_trip_invite(
    response: Response,
    body: InviteTokenIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_invite_limiter),
) -> InviteAcceptOut:
    """Accept an invite token submitted in the JSON body and join the trip."""
    response.headers["Cache-Control"] = "no-store"
    await _enforce_invite_rate_limit(profile.id, limiter)
    outcome, created = await accept_invite(db, profile.id, body.token)
    response.status_code = (
        status.HTTP_201_CREATED if created else status.HTTP_200_OK
    )
    return outcome
