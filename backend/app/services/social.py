from datetime import datetime, timezone
import uuid
from fastapi import status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.profile import Profile
from app.models.trip import TripDay, TripItem
from app.models.trip_social import StopVote, TripComment
from app.schemas.social import (
    CommentAuthorOut,
    CommentListOut,
    CommentOut,
    SocialSummaryOut,
    VoteOut,
    VoteSummaryOut,
)
from app.services.trips.access import (
    ROLE_RANK,
    format_owner_name,
    require_comment_delete_allowed,
    require_comment_edit_allowed,
    require_trip_role,
)

_MAX_VOTER_NAMES = 10


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _comment_to_out(
    comment: TripComment,
    author_profile: Profile | None,
    *,
    caller_id: uuid.UUID,
    caller_role: str,
) -> CommentOut:
    is_deleted = comment.deleted_at is not None
    is_mine = comment.author_id == caller_id
    is_owner = ROLE_RANK.get(caller_role, 0) >= ROLE_RANK["OWNER"]
    return CommentOut(
        id=comment.id,
        day_id=comment.day_id,
        author=CommentAuthorOut(
            user_id=comment.author_id,
            display_name=format_owner_name(
                author_profile.display_name if author_profile else None
            ),
            avatar_url=author_profile.avatar_url if author_profile else None,
        ),
        body="" if is_deleted else comment.body,
        created_at=comment.created_at,
        edited_at=comment.edited_at,
        deleted=is_deleted,
        is_mine=is_mine,
        can_edit=(not is_deleted) and is_mine,
        can_delete=(not is_deleted) and (is_mine or is_owner),
    )


async def _ensure_trip_day(
    db: AsyncSession,
    trip_id: uuid.UUID,
    day_id: uuid.UUID,
) -> TripDay:
    row = (
        await db.execute(
            select(TripDay).where(
                TripDay.id == day_id,
                TripDay.trip_id == trip_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "day_not_found",
            "Day not found.",
        )
    return row


async def _ensure_trip_item(
    db: AsyncSession,
    trip_id: uuid.UUID,
    item_id: uuid.UUID,
) -> TripItem:
    row = (
        await db.execute(
            select(TripItem)
            .join(TripDay, TripDay.id == TripItem.day_id)
            .where(TripItem.id == item_id, TripDay.trip_id == trip_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "item_not_found",
            "Stop not found.",
        )
    return row


async def list_comments(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    *,
    day_id: uuid.UUID | None = None,
    limit: int = 100,
    before: datetime | None = None,
) -> CommentListOut:
    """List up to `limit` newest comments for a day thread or general chat, ordered oldest-first."""
    _, member = await require_trip_role(db, trip_id, caller_id, "VIEWER")

    filters = [TripComment.trip_id == trip_id]
    if day_id is None:
        filters.append(TripComment.day_id.is_(None))
    else:
        await _ensure_trip_day(db, trip_id, day_id)
        filters.append(TripComment.day_id == day_id)

    if before is not None:
        filters.append(TripComment.created_at < before)

    rows = (
        await db.execute(
            select(TripComment, Profile)
            .outerjoin(Profile, Profile.id == TripComment.author_id)
            .where(*filters)
            .order_by(TripComment.created_at.desc(), TripComment.id.desc())
            .limit(limit + 1)
        )
    ).all()

    has_more = len(rows) > limit
    page_rows = list(reversed(rows[:limit]))
    items = [
        _comment_to_out(
            comment,
            prof,
            caller_id=caller_id,
            caller_role=member.role,
        )
        for comment, prof in page_rows
    ]
    return CommentListOut(items=items, has_more=has_more)


async def add_comment(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    *,
    day_id: uuid.UUID | None,
    body: str,
) -> CommentOut:
    """Post a plain-text comment without modifying trips.updated_at."""
    _, member = await require_trip_role(db, trip_id, caller_id, "VIEWER")

    if day_id is not None:
        await _ensure_trip_day(db, trip_id, day_id)

    row = TripComment(
        trip_id=trip_id,
        day_id=day_id,
        author_id=caller_id,
        body=body,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    prof = await db.get(Profile, caller_id)
    return _comment_to_out(row, prof, caller_id=caller_id, caller_role=member.role)


async def edit_comment(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    comment_id: uuid.UUID,
    body: str,
) -> CommentOut:
    """Edit an existing non-deleted comment (author only)."""
    _, member = await require_trip_role(db, trip_id, caller_id, "VIEWER")

    row = (
        await db.execute(
            select(TripComment).where(
                TripComment.id == comment_id,
                TripComment.trip_id == trip_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "comment_not_found",
            "Comment not found.",
        )

    require_comment_edit_allowed(row.author_id, caller_id)

    if row.deleted_at is not None:
        raise AppError(
            status.HTTP_409_CONFLICT,
            "comment_deleted",
            "Deleted comments cannot be edited.",
        )

    row.body = body
    row.edited_at = _utc_now()
    await db.commit()
    await db.refresh(row)

    prof = await db.get(Profile, row.author_id)
    return _comment_to_out(row, prof, caller_id=caller_id, caller_role=member.role)


async def delete_comment(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    comment_id: uuid.UUID,
) -> None:
    """Soft-delete a comment (author or trip OWNER only, idempotent)."""
    _, member = await require_trip_role(db, trip_id, caller_id, "VIEWER")

    row = (
        await db.execute(
            select(TripComment).where(
                TripComment.id == comment_id,
                TripComment.trip_id == trip_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise AppError(
            status.HTTP_404_NOT_FOUND,
            "comment_not_found",
            "Comment not found.",
        )

    require_comment_delete_allowed(member.role, row.author_id, caller_id)

    if row.deleted_at is None:
        row.body = ""
        row.deleted_at = _utc_now()
        await db.commit()


async def _load_item_vote_out(
    db: AsyncSession,
    item_id: uuid.UUID,
    caller_id: uuid.UUID,
) -> VoteOut:
    rows = (
        await db.execute(
            select(StopVote.user_id, Profile.display_name)
            .outerjoin(Profile, Profile.id == StopVote.user_id)
            .where(StopVote.item_id == item_id)
            .order_by(StopVote.created_at.asc(), StopVote.user_id.asc())
        )
    ).all()

    mine = any(uid == caller_id for uid, _ in rows)
    voters = [format_owner_name(name) for _, name in rows[:_MAX_VOTER_NAMES]]
    return VoteOut(
        item_id=item_id,
        count=len(rows),
        mine=mine,
        voters=voters,
    )


async def vote_stop(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    item_id: uuid.UUID,
) -> VoteOut:
    """Add caller's thumbs-up vote to a stop (idempotent; does not touch trips.updated_at)."""
    await require_trip_role(db, trip_id, caller_id, "VIEWER")
    await _ensure_trip_item(db, trip_id, item_id)

    existing = (
        await db.execute(
            select(StopVote).where(
                StopVote.item_id == item_id,
                StopVote.user_id == caller_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(StopVote(item_id=item_id, user_id=caller_id, trip_id=trip_id))
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()

    return await _load_item_vote_out(db, item_id, caller_id)


async def unvote_stop(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
    item_id: uuid.UUID,
) -> VoteOut:
    """Remove caller's thumbs-up vote from a stop (idempotent; does not touch trips.updated_at)."""
    await require_trip_role(db, trip_id, caller_id, "VIEWER")
    await _ensure_trip_item(db, trip_id, item_id)

    await db.execute(
        delete(StopVote).where(
            StopVote.item_id == item_id,
            StopVote.user_id == caller_id,
        )
    )
    await db.commit()
    return await _load_item_vote_out(db, item_id, caller_id)


async def get_social_summary(
    db: AsyncSession,
    trip_id: uuid.UUID,
    caller_id: uuid.UUID,
) -> SocialSummaryOut:
    """Fetch comment counts, stop votes, and latest_activity_at for 10s polling."""
    await require_trip_role(db, trip_id, caller_id, "VIEWER")

    # Query 1: non-deleted comment counts per day + "general"
    comment_group_rows = (
        await db.execute(
            select(TripComment.day_id, func.count(TripComment.id))
            .where(
                TripComment.trip_id == trip_id,
                TripComment.deleted_at.is_(None),
            )
            .group_by(TripComment.day_id)
        )
    ).all()

    comment_counts: dict[str, int] = {"general": 0}
    for day_id, cnt in comment_group_rows:
        key = "general" if day_id is None else str(day_id)
        comment_counts[key] = int(cnt)

    # Latest comment timestamp across created/edited/deleted (including deletions)
    max_comment_row = (
        await db.execute(
            select(
                func.max(TripComment.created_at),
                func.max(TripComment.edited_at),
                func.max(TripComment.deleted_at),
            ).where(TripComment.trip_id == trip_id)
        )
    ).one()

    # Query 2: all votes for trip joined with display names
    vote_rows = (
        await db.execute(
            select(
                StopVote.item_id,
                StopVote.user_id,
                StopVote.created_at,
                Profile.display_name,
            )
            .outerjoin(Profile, Profile.id == StopVote.user_id)
            .where(StopVote.trip_id == trip_id)
            .order_by(StopVote.created_at.asc(), StopVote.user_id.asc())
        )
    ).all()

    vote_acc: dict[str, dict] = {}
    latest_candidates: list[datetime] = []
    for dt in max_comment_row:
        utc_dt = _as_utc(dt)
        if utc_dt is not None:
            latest_candidates.append(utc_dt)

    for item_id, user_id, created_at, display_name in vote_rows:
        utc_vote = _as_utc(created_at)
        if utc_vote is not None:
            latest_candidates.append(utc_vote)
        key = str(item_id)
        entry = vote_acc.get(key)
        if entry is None:
            entry = {"count": 0, "mine": False, "voters": []}
            vote_acc[key] = entry
        entry["count"] += 1
        if user_id == caller_id:
            entry["mine"] = True
        if len(entry["voters"]) < _MAX_VOTER_NAMES:
            entry["voters"].append(format_owner_name(display_name))

    votes = {
        key: VoteSummaryOut(**vals)
        for key, vals in vote_acc.items()
        if vals["count"] > 0
    }
    latest_activity_at = max(latest_candidates) if latest_candidates else None

    return SocialSummaryOut(
        comment_counts=comment_counts,
        votes=votes,
        latest_activity_at=latest_activity_at,
    )
