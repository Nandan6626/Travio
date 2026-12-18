from datetime import datetime
from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_comment_limiter, get_current_profile, get_vote_limiter
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.social import (
    CommentEditIn,
    CommentIn,
    CommentListOut,
    CommentOut,
    SocialSummaryOut,
    VoteOut,
)
from app.services.rate_limit import SlidingWindowLimiter
from app.services.social import (
    add_comment,
    delete_comment,
    edit_comment,
    get_social_summary,
    list_comments,
    unvote_stop,
    vote_stop,
)

router = APIRouter(prefix="/trips", tags=["social"])


async def _enforce_rate_limit(
    user_id: uuid.UUID,
    limiter: SlidingWindowLimiter,
    limit: int,
    detail: str,
) -> None:
    allowed, _retry_after = await limiter.check(str(user_id), limit=limit)
    if not allowed:
        raise AppError(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "rate_limited",
            detail,
        )


def _parse_day_id_param(raw: str | None) -> uuid.UUID | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned or cleaned.lower() == "general":
        return None
    try:
        return uuid.UUID(cleaned)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="day_id must be a valid UUID or 'general'",
        ) from exc


@router.get("/{trip_id}/comments", response_model=CommentListOut)
async def get_trip_comments(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    day_id: Annotated[str | None, Query()] = None,
    limit: Annotated[int | None, Query(ge=1, le=200)] = None,
    before: Annotated[datetime | None, Query()] = None,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> CommentListOut:
    """List comments for a trip day thread or general chat (any trip member)."""
    response.headers["Cache-Control"] = "no-store"
    settings = get_settings()
    parsed_day_id = _parse_day_id_param(day_id)
    effective_limit = limit if limit is not None else settings.comment_page_size
    return await list_comments(
        db,
        trip_id,
        profile.id,
        day_id=parsed_day_id,
        limit=effective_limit,
        before=before,
    )


@router.post(
    "/{trip_id}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
)
async def post_trip_comment(
    trip_id: Annotated[uuid.UUID, Path()],
    body: CommentIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_comment_limiter),
) -> CommentOut:
    """Add a comment to a day thread or general trip chat (any trip member)."""
    await _enforce_rate_limit(
        profile.id,
        limiter,
        get_settings().comments_per_minute,
        "You're sending comments too fast. Wait a moment.",
    )
    return await add_comment(
        db,
        trip_id,
        profile.id,
        day_id=body.day_id,
        body=body.body,
    )


@router.patch("/{trip_id}/comments/{comment_id}", response_model=CommentOut)
async def patch_trip_comment(
    trip_id: Annotated[uuid.UUID, Path()],
    comment_id: Annotated[uuid.UUID, Path()],
    body: CommentEditIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> CommentOut:
    """Edit an existing comment (author only)."""
    return await edit_comment(db, trip_id, profile.id, comment_id, body.body)


@router.delete(
    "/{trip_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_trip_comment(
    trip_id: Annotated[uuid.UUID, Path()],
    comment_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Soft-delete a comment (author or trip owner)."""
    await delete_comment(db, trip_id, profile.id, comment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{trip_id}/items/{item_id}/vote", response_model=VoteOut)
async def put_stop_vote(
    trip_id: Annotated[uuid.UUID, Path()],
    item_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_vote_limiter),
) -> VoteOut:
    """Thumbs-up a stop (idempotent, any trip member)."""
    await _enforce_rate_limit(
        profile.id,
        limiter,
        get_settings().votes_per_minute,
        "You're voting too fast. Wait a moment.",
    )
    return await vote_stop(db, trip_id, profile.id, item_id)


@router.delete("/{trip_id}/items/{item_id}/vote", response_model=VoteOut)
async def delete_stop_vote(
    trip_id: Annotated[uuid.UUID, Path()],
    item_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> VoteOut:
    """Remove thumbs-up from a stop (idempotent, any trip member)."""
    return await unvote_stop(db, trip_id, profile.id, item_id)


@router.get("/{trip_id}/social", response_model=SocialSummaryOut)
async def read_trip_social_summary(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SocialSummaryOut:
    """Return comment counts per day, votes per stop, and latest_activity_at for polling."""
    response.headers["Cache-Control"] = "no-store"
    return await get_social_summary(db, trip_id, profile.id)
