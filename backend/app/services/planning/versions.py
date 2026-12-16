from datetime import datetime, timezone
import uuid
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.planning import PlanningMessage, PlanningSession, PlanningVersion


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def create_version(
    db: AsyncSession,
    session: PlanningSession,
    snapshot: dict,
    source: str,
    instruction: str | None = None,
    summary: str | None = None,
    *,
    parent_version: int | None = None,
    max_versions: int | None = None,
    commit: bool = True,
) -> PlanningVersion:
    """Append an immutable version row and point the session snapshot at it."""
    limit = max_versions if max_versions is not None else get_settings().plan_max_versions
    count = (
        await db.execute(
            select(func.count())
            .select_from(PlanningVersion)
            .where(PlanningVersion.session_id == session.id)
        )
    ).scalar_one()

    if count >= limit:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="too_many_versions",
            detail="This plan has too many changes. Start a new plan.",
        )

    max_ver = (
        await db.execute(
            select(func.max(PlanningVersion.version)).where(
                PlanningVersion.session_id == session.id
            )
        )
    ).scalar_one()

    if max_ver is None:
        base_ver = session.snapshot_version if (source != "initial" and session.snapshot_version > 0) else 0
        next_version = base_ver + 1
    else:
        next_version = int(max_ver) + 1

    if source == "initial":
        resolved_parent: int | None = None
    elif source == "edit":
        resolved_parent = (
            parent_version
            if parent_version is not None
            else (session.snapshot_version if session.snapshot_version > 0 else None)
        )
    else:  # undo
        resolved_parent = parent_version

    row = PlanningVersion(
        session_id=session.id,
        version=next_version,
        parent_version=resolved_parent,
        source=source,
        instruction=instruction[:2000] if instruction else None,
        summary=summary[:500] if summary else None,
        snapshot=snapshot,
    )
    db.add(row)

    session.snapshot = snapshot
    session.snapshot_version = next_version
    session.updated_at = _utc_now()

    if commit:
        await db.commit()
        await db.refresh(row)
    else:
        await db.flush()

    return row


async def undo(
    db: AsyncSession,
    session: PlanningSession,
    *,
    max_versions: int | None = None,
) -> PlanningVersion:
    """Undo the current plan change by creating a new version with the parent's snapshot."""
    current = (
        await db.execute(
            select(PlanningVersion).where(
                PlanningVersion.session_id == session.id,
                PlanningVersion.version == session.snapshot_version,
            )
        )
    ).scalar_one_or_none()

    if current is None or current.parent_version is None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="nothing_to_undo",
            detail="There is nothing to undo.",
        )

    parent = (
        await db.execute(
            select(PlanningVersion).where(
                PlanningVersion.session_id == session.id,
                PlanningVersion.version == current.parent_version,
            )
        )
    ).scalar_one_or_none()

    if parent is None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="nothing_to_undo",
            detail="There is nothing to undo.",
        )

    version_row = await create_version(
        db,
        session,
        parent.snapshot,
        "undo",
        summary="Undid the last change.",
        parent_version=parent.parent_version,
        max_versions=max_versions,
        commit=False,
    )
    db.add(
        PlanningMessage(
            session_id=session.id,
            role="assistant",
            kind="note",
            content="Undid the last change.",
        )
    )
    await db.commit()
    await db.refresh(version_row)
    await db.refresh(session)
    return version_row


async def list_versions(
    db: AsyncSession,
    session: PlanningSession,
) -> list[dict]:
    """Return version metadata rows for session newest first, without snapshots."""
    result = await db.execute(
        select(
            PlanningVersion.version,
            PlanningVersion.parent_version,
            PlanningVersion.source,
            PlanningVersion.instruction,
            PlanningVersion.summary,
            PlanningVersion.created_at,
        )
        .where(PlanningVersion.session_id == session.id)
        .order_by(PlanningVersion.version.desc())
    )
    return [
        {
            "version": row.version,
            "parent_version": row.parent_version,
            "source": row.source,
            "instruction": row.instruction,
            "summary": row.summary,
            "created_at": row.created_at,
        }
        for row in result.all()
    ]


async def get_version(
    db: AsyncSession,
    session: PlanningSession,
    version_num: int,
) -> dict:
    """Return the snapshot dict for version_num or raise 404."""
    row = (
        await db.execute(
            select(PlanningVersion).where(
                PlanningVersion.session_id == session.id,
                PlanningVersion.version == version_num,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Version not found",
        )
    return row.snapshot


async def get_current_version_info(
    db: AsyncSession,
    session: PlanningSession,
) -> tuple[bool, str | None]:
    """Return (can_undo, last_change_summary) for the session's current version."""
    if session.snapshot_version < 1 or session.snapshot is None:
        return False, None

    row = (
        await db.execute(
            select(PlanningVersion.parent_version, PlanningVersion.summary).where(
                PlanningVersion.session_id == session.id,
                PlanningVersion.version == session.snapshot_version,
            )
        )
    ).first()
    if row is None:
        return False, None

    can_undo = session.status == "READY" and row.parent_version is not None
    return can_undo, row.summary
