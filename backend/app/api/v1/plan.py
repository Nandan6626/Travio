import logging
from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, Path, Query, Response, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_current_profile,
    get_plan_generate_limiter,
    get_plan_runner,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.planning import (
    PlanAcceptedOut,
    PlanGenerateIn,
    PlanMessageIn,
    PlanMessageOut,
    PlanSessionDetailOut,
    PlanSessionListOut,
    PlanSessionRenameIn,
    PlanSessionSummaryOut,
    PlanVersionDetailOut,
    PlanVersionSummaryOut,
)
from app.schemas.trip import ApplyIn, ApplyOut
from app.services.planning.factory import is_ai_planner_configured
from app.services.planning.repository import (
    add_user_answer_and_requeue,
    add_user_edit_and_requeue,
    count_active_for_user,
    create_session,
    delete_owned_session,
    get_owned_session,
    list_sessions,
    rename_session,
)
from app.services.planning.runner import PlanRunner
from app.services.planning.versions import (
    get_current_version_info,
    get_version,
    list_versions,
    undo,
)
from app.services.rate_limit import SlidingWindowLimiter
from app.services.saved_places import wants_saved_places
from app.services.travel_profile import extract_planned_for
from app.services.trips.apply import apply_plan_to_trip

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/plan", tags=["plan"])


async def _enforce_generate_rate_limit(
    user_id: uuid.UUID,
    limiter: SlidingWindowLimiter,
) -> None:
    settings = get_settings()
    allowed, retry_after = await limiter.check(
        str(user_id),
        limit=settings.plan_generate_rate_limit_per_minute,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many plan requests. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post(
    "/generate",
    response_model=PlanAcceptedOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_plan(
    body: PlanGenerateIn,
    response: Response,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_plan_generate_limiter),
    runner: PlanRunner = Depends(get_plan_runner),
) -> PlanAcceptedOut:
    """Start an asynchronous trip-planning session for the signed-in user."""
    await _enforce_generate_rate_limit(profile.id, limiter)

    settings = get_settings()
    if (
        settings.planner_backend.strip().lower() == "ai"
        and not is_ai_planner_configured(settings)
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI planner is not set up",
        )

    active_count = await count_active_for_user(db, profile.id)
    if active_count >= settings.plan_max_active_per_user:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="You already have plans running. Please wait for one to finish.",
        )

    prompt_text = body.prompt
    # Persist the optional saved-places toggle inside the stored prompt text without altering DB schema.
    marker = " (Use my saved places.)"
    if body.use_saved_places and not wants_saved_places(prompt_text):
        max_prefix = 2000 - len(marker)
        prompt_text = prompt_text[:max_prefix].rstrip() + marker

    session = await create_session(db, profile.id, prompt_text)
    logger.debug("Created planning session %s for prompt %r", session.id, prompt_text)
    runner.start(session.id)

    response.headers["Location"] = f"/api/v1/plan/sessions/{session.id}"
    return PlanAcceptedOut(
        session_id=session.id,
        status="PENDING",
        poll_after_ms=2000,
    )


def _to_session_summary(row, applied_trip_title: str | None) -> PlanSessionSummaryOut:
    snap = row.snapshot if isinstance(row.snapshot, dict) else None
    dest = snap.get("destination") if snap else None
    dest_name = dest.get("name") if isinstance(dest, dict) else None
    num_days = snap.get("num_days") if snap else None
    if num_days is None and snap and isinstance(snap.get("days"), list):
        num_days = len(snap["days"])
    return PlanSessionSummaryOut(
        id=row.id,
        title=row.title,
        status=row.status,
        created_at=row.created_at,
        updated_at=row.updated_at,
        has_plan=snap is not None,
        destination_name=dest_name if isinstance(dest_name, str) else None,
        num_days=int(num_days) if isinstance(num_days, int) else None,
        applied_trip_id=row.applied_trip_id,
        applied_trip_title=applied_trip_title,
        current_version=row.snapshot_version,
    )


@router.get("/sessions", response_model=PlanSessionListOut)
async def get_plan_sessions(
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> PlanSessionListOut:
    """List the signed-in user's planning sessions newest first."""
    rows, has_more = await list_sessions(db, profile.id, limit, offset)
    return PlanSessionListOut(
        sessions=[
            _to_session_summary(row, applied_trip_title)
            for row, applied_trip_title in rows
        ],
        limit=limit,
        offset=offset,
        has_more=has_more,
    )


@router.patch("/sessions/{session_id}", response_model=PlanSessionSummaryOut)
async def rename_plan_session(
    body: PlanSessionRenameIn,
    session_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> PlanSessionSummaryOut:
    """Rename an owned planning session in any status."""
    session = await get_owned_session(db, session_id, profile.id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )
    updated, applied_title = await rename_session(db, session, body.title)
    return _to_session_summary(updated, applied_title)


async def _build_session_detail(
    db: AsyncSession,
    session,
) -> PlanSessionDetailOut:
    can_undo, last_change_summary = await get_current_version_info(db, session)
    poll_after_ms = 2000 if session.status in {"PENDING", "RUNNING"} else None
    return PlanSessionDetailOut(
        id=session.id,
        title=session.title,
        status=session.status,
        step=session.step,
        progress=session.progress,
        error_code=session.error_code,
        error_message=session.error_message,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[PlanMessageOut.model_validate(msg) for msg in session.messages],
        snapshot=session.snapshot,
        snapshot_version=session.snapshot_version,
        current_version=session.snapshot_version,
        can_undo=can_undo,
        last_change_summary=last_change_summary,
        planned_for=extract_planned_for(session.snapshot),
        poll_after_ms=poll_after_ms,
        applied_trip_id=session.applied_trip_id,
        applied_snapshot_version=session.applied_snapshot_version,
        applied_at=session.applied_at,
    )


@router.get("/sessions/{session_id}", response_model=PlanSessionDetailOut)
async def get_plan_session(
    response: Response,
    session_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> PlanSessionDetailOut:
    """Return status, progress, messages, and latest itinerary snapshot for one owned session."""
    response.headers["Cache-Control"] = "no-store"
    session = await get_owned_session(db, session_id, profile.id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    return await _build_session_detail(db, session)


@router.post(
    "/sessions/{session_id}/messages",
    response_model=PlanAcceptedOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def post_plan_message(
    body: PlanMessageIn,
    response: Response,
    session_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_plan_generate_limiter),
    runner: PlanRunner = Depends(get_plan_runner),
) -> PlanAcceptedOut:
    """Submit an answer in NEEDS_INPUT or an edit request in READY."""
    session = await get_owned_session(db, session_id, profile.id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    if session.status in {"PENDING", "RUNNING"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Please wait until the current change finishes.",
        )

    if session.status == "NEEDS_INPUT":
        logger.debug("Re-queueing planning session %s after user answer", session.id)
        await add_user_answer_and_requeue(db, session, body.content)
        runner.start(session.id)
        response.headers["Location"] = f"/api/v1/plan/sessions/{session.id}"
        return PlanAcceptedOut(
            session_id=session.id,
            status="PENDING",
            poll_after_ms=2000,
        )

    if session.status == "READY":
        await _enforce_generate_rate_limit(profile.id, limiter)
        settings = get_settings()
        if (
            settings.planner_backend.strip().lower() == "ai"
            and not is_ai_planner_configured(settings)
        ):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The AI planner is not set up",
            )
        active_count = await count_active_for_user(db, profile.id)
        if active_count >= settings.plan_max_active_per_user:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="You already have plans running. Please wait for one to finish.",
            )

        logger.debug("Queueing edit on planning session %s", session.id)
        await add_user_edit_and_requeue(db, session, body.content)
        runner.start(session.id)
        response.headers["Location"] = f"/api/v1/plan/sessions/{session.id}"
        return PlanAcceptedOut(
            session_id=session.id,
            status="PENDING",
            poll_after_ms=2000,
        )

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="This session is not waiting for an answer.",
    )


@router.post("/sessions/{session_id}/undo", response_model=PlanSessionDetailOut)
async def undo_plan_session(
    response: Response,
    session_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> PlanSessionDetailOut:
    """Undo the last edit by appending a new version with the previous snapshot."""
    response.headers["Cache-Control"] = "no-store"
    session = await get_owned_session(db, session_id, profile.id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    if session.status != "READY":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Please wait until the current change finishes.",
        )

    await undo(db, session)
    refreshed = await get_owned_session(db, session_id, profile.id)
    assert refreshed is not None
    return await _build_session_detail(db, refreshed)


@router.get("/sessions/{session_id}/versions", response_model=list[PlanVersionSummaryOut])
async def get_plan_versions(
    session_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> list[PlanVersionSummaryOut]:
    """List version metadata for an owned planning session newest first."""
    session = await get_owned_session(db, session_id, profile.id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )
    rows = await list_versions(db, session)
    return [PlanVersionSummaryOut(**item) for item in rows]


@router.get("/sessions/{session_id}/versions/{version_num}", response_model=PlanVersionDetailOut)
async def get_plan_version_detail(
    session_id: Annotated[uuid.UUID, Path()],
    version_num: Annotated[int, Path(ge=1)],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> PlanVersionDetailOut:
    """Return one historical snapshot for an owned planning session."""
    session = await get_owned_session(db, session_id, profile.id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )
    snapshot = await get_version(db, session, version_num)
    return PlanVersionDetailOut(version=version_num, snapshot=snapshot)


@router.post("/sessions/{session_id}/apply", response_model=ApplyOut)
async def apply_session(
    body: ApplyIn,
    session_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> ApplyOut:
    """Save a READY planning session's itinerary into a new or existing trip."""
    return await apply_plan_to_trip(db, profile.id, session_id, body)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan_session(
    session_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
    runner: PlanRunner = Depends(get_plan_runner),
) -> Response:
    """Cancel any active task and delete an owned planning session."""
    session = await get_owned_session(db, session_id, profile.id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    runner.cancel(session.id)
    await delete_owned_session(db, session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
