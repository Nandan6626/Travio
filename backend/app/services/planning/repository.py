from datetime import datetime, timezone
import uuid
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.planning import PlanningMessage, PlanningSession
from app.models.trip import Trip


def make_title(prompt: str) -> str:
    """Create a clean session title from the first 60 characters of the prompt."""
    cleaned = " ".join(prompt.strip().split())
    if len(cleaned) <= 60:
        return cleaned
    return cleaned[:60].rstrip()


async def create_session(
    db: AsyncSession,
    user_id: uuid.UUID,
    prompt: str,
) -> PlanningSession:
    """Create a PENDING planning session with its initial user prompt message."""
    session = PlanningSession(
        user_id=user_id,
        title=make_title(prompt),
        status="PENDING",
        progress=0,
        prompt=prompt,
    )
    db.add(session)
    await db.flush()

    message = PlanningMessage(
        session_id=session.id,
        role="user",
        kind="prompt",
        content=prompt,
    )
    db.add(message)
    await db.commit()
    await db.refresh(session)
    return session


async def count_active_for_user(db: AsyncSession, user_id: uuid.UUID) -> int:
    """Count PENDING or RUNNING sessions owned by the given user."""
    result = await db.execute(
        select(func.count())
        .select_from(PlanningSession)
        .where(
            PlanningSession.user_id == user_id,
            PlanningSession.status.in_(["PENDING", "RUNNING"]),
        )
    )
    return int(result.scalar_one())


async def list_sessions(
    db: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[tuple[PlanningSession, str | None]], bool]:
    """List sessions owned by user_id newest first, returning ((session, trip_title), has_more)."""
    result = await db.execute(
        select(PlanningSession, Trip.title)
        .outerjoin(Trip, PlanningSession.applied_trip_id == Trip.id)
        .where(PlanningSession.user_id == user_id)
        .order_by(PlanningSession.created_at.desc(), PlanningSession.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    rows = [(r[0], r[1]) for r in result.all()]
    has_more = len(rows) > limit
    return rows[:limit], has_more


async def rename_session(
    db: AsyncSession,
    session: PlanningSession,
    title: str,
) -> tuple[PlanningSession, str | None]:
    """Rename a planning session and return it with any applied trip title."""
    session.title = title
    session.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)
    applied_title: str | None = None
    if session.applied_trip_id is not None:
        applied_title = (
            await db.execute(
                select(Trip.title).where(Trip.id == session.applied_trip_id)
            )
        ).scalar_one_or_none()
    return session, applied_title


async def get_owned_session(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_id: uuid.UUID,
) -> PlanningSession | None:
    """Fetch a planning session with messages only if owned by user_id."""
    result = await db.execute(
        select(PlanningSession)
        .options(selectinload(PlanningSession.messages))
        .where(
            PlanningSession.id == session_id,
            PlanningSession.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def add_user_answer_and_requeue(
    db: AsyncSession,
    session: PlanningSession,
    content: str,
) -> PlanningSession:
    """Append an answer message and reset a NEEDS_INPUT session to PENDING."""
    message = PlanningMessage(
        session_id=session.id,
        role="user",
        kind="answer",
        content=content,
    )
    db.add(message)
    session.status = "PENDING"
    session.step = None
    session.progress = 0
    session.error_code = None
    session.error_message = None
    session.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)
    return session


async def add_user_edit_and_requeue(
    db: AsyncSession,
    session: PlanningSession,
    content: str,
) -> PlanningSession:
    """Append a user edit message and queue an edit run while preserving the snapshot."""
    message = PlanningMessage(
        session_id=session.id,
        role="user",
        kind="edit",
        content=content,
    )
    db.add(message)
    session.status = "PENDING"
    session.step = "understanding"
    session.progress = 0
    session.error_code = None
    session.error_message = None
    session.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)
    return session


async def delete_owned_session(
    db: AsyncSession,
    session: PlanningSession,
) -> None:
    """Delete an owned planning session (messages cascade)."""
    await db.delete(session)
    await db.commit()
