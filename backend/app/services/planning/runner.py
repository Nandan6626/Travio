import asyncio
from collections.abc import Callable
import copy
from datetime import datetime, timedelta, timezone
import logging
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.core.errors import AppError
from app.models.planning import PlanningMessage, PlanningSession
from app.models.profile import Profile
from app.models.travel_profile import TravelProfile
from app.schemas.itinerary import ItineraryInvalid, validate_itinerary
from app.services.saved_places import list_saved_places_for_planning, wants_saved_places
from app.services.travel_profile import to_planner_profile
from app.services.planning.base import (
    NeedsInput,
    PlanMessageInput,
    PlanProfileInput,
    PlanRequest,
    Planner,
    PlannerError,
    Ready,
)
from app.services.planning.versions import create_version

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class PlanRunner:
    """Runs trip-planning jobs as bounded background asyncio tasks."""

    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        planner_factory: Callable[[Settings], Planner],
        settings: Settings,
    ) -> None:
        self.sessionmaker = sessionmaker
        self.planner_factory = planner_factory
        self.settings = settings
        self._tasks: dict[uuid.UUID, asyncio.Task[None]] = {}
        self._semaphore = asyncio.Semaphore(max(1, settings.plan_max_concurrent_runs))

    def start(self, session_id: uuid.UUID) -> asyncio.Task[None]:
        """Schedule a background planning run if one is not already active."""
        existing = self._tasks.get(session_id)
        if existing is not None and not existing.done():
            return existing

        task = asyncio.create_task(self._run(session_id))
        self._tasks[session_id] = task

        def _cleanup(done_task: asyncio.Task[None]) -> None:
            if self._tasks.get(session_id) is done_task:
                self._tasks.pop(session_id, None)

        task.add_done_callback(_cleanup)
        return task

    def cancel(self, session_id: uuid.UUID) -> None:
        """Cancel an in-flight background task for session_id if running."""
        task = self._tasks.get(session_id)
        if task is not None and not task.done():
            task.cancel()

    async def wait_idle(self) -> None:
        """Wait until all scheduled background planning tasks finish (for tests)."""
        while self._tasks:
            pending = list(self._tasks.values())
            await asyncio.gather(*pending, return_exceptions=True)

    async def shutdown(self) -> None:
        """Cancel all running planning tasks and await clean completion."""
        tasks = [t for t in self._tasks.values() if not t.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()

    async def recover_stale(self) -> int:
        """Recover stale PENDING/RUNNING sessions; keep snapshots intact for interrupted edits."""
        cutoff = _utc_now() - timedelta(
            minutes=max(0, self.settings.plan_stale_after_minutes)
        )
        recovered = 0
        async with self.sessionmaker() as db:
            result = await db.execute(
                select(PlanningSession).where(
                    PlanningSession.status.in_(["PENDING", "RUNNING"])
                )
            )
            rows = list(result.scalars().all())
            now = _utc_now()
            for row in rows:
                if _as_utc(row.updated_at) <= cutoff:
                    if row.snapshot is not None:
                        msg = "The server restarted while updating. Your plan is unchanged."
                        row.status = "READY"
                        row.progress = 100
                        row.step = None
                        row.error_code = "interrupted"
                        row.error_message = msg
                        row.finished_at = now
                        row.updated_at = now
                        db.add(
                            PlanningMessage(
                                session_id=row.id,
                                role="assistant",
                                kind="error",
                                content=msg,
                            )
                        )
                    else:
                        row.status = "FAILED"
                        row.step = None
                        row.error_code = "interrupted"
                        row.error_message = (
                            "The server restarted while planning. Please try again."
                        )
                        row.finished_at = now
                        row.updated_at = now
                    recovered += 1
            if recovered:
                await db.commit()
        return recovered

    async def _update_progress(
        self,
        session_id: uuid.UUID,
        step_key: str,
        progress: int,
    ) -> None:
        """Best-effort progress update in its own short DB transaction."""
        try:
            async with self.sessionmaker() as db:
                row = await db.get(PlanningSession, session_id)
                if row is None or row.status != "RUNNING":
                    return
                row.step = step_key
                row.progress = max(0, min(100, int(progress)))
                row.updated_at = _utc_now()
                await db.commit()
        except Exception as exc:
            logger.warning(
                "Progress update failed session_id=%s step=%s err=%s",
                session_id,
                step_key,
                type(exc).__name__,
            )

    async def _mark_failed(
        self,
        session_id: uuid.UUID,
        error_code: str,
        error_message: str,
        add_message: bool = True,
        is_edit: bool = False,
    ) -> None:
        async with self.sessionmaker() as db:
            row = await db.get(PlanningSession, session_id)
            if row is None:
                return
            if is_edit or row.snapshot is not None:
                row.status = "READY"
                row.progress = 100
            else:
                row.status = "FAILED"
            row.step = None
            row.error_code = error_code[:40]
            row.error_message = error_message[:300]
            row.finished_at = _utc_now()
            row.updated_at = _utc_now()
            if add_message:
                db.add(
                    PlanningMessage(
                        session_id=session_id,
                        role="assistant",
                        kind="error",
                        content=error_message[:4000],
                    )
                )
            await db.commit()

    async def _run(self, session_id: uuid.UUID) -> None:
        async with self._semaphore:
            plan_request: PlanRequest | None = None
            is_edit = False
            edit_instruction: str | None = None

            async with self.sessionmaker() as db:
                result = await db.execute(
                    select(PlanningSession)
                    .options(selectinload(PlanningSession.messages))
                    .where(PlanningSession.id == session_id)
                )
                session = result.scalar_one_or_none()
                if session is None:
                    return

                is_edit = session.snapshot is not None
                if is_edit:
                    for msg in reversed(session.messages):
                        if msg.role == "user" and msg.kind == "edit":
                            edit_instruction = msg.content
                            break

                session.status = "RUNNING"
                session.started_at = _utc_now()
                session.finished_at = None
                session.attempt += 1
                session.step = "understanding"
                session.progress = 5
                session.error_code = None
                session.error_message = None
                session.updated_at = _utc_now()
                await db.commit()

                profile = await db.get(Profile, session.user_id)
                travel_profile = await db.get(TravelProfile, session.user_id)
                profile_input = (
                    PlanProfileInput(
                        home_city=profile.home_city,
                        currency=profile.currency,
                    )
                    if profile is not None
                    else None
                )
                messages_input = [
                    PlanMessageInput(role=m.role, kind=m.kind, content=m.content)
                    for m in session.messages
                ]
                include_saved = (
                    wants_saved_places(session.prompt)
                    or wants_saved_places(edit_instruction)
                    or any(
                        m.role == "user" and wants_saved_places(m.content)
                        for m in session.messages
                    )
                )
                saved_places_input = (
                    await list_saved_places_for_planning(db, session.user_id)
                    if include_saved
                    else None
                )
                plan_request = PlanRequest(
                    session_id=session.id,
                    user_id=session.user_id,
                    prompt=session.prompt,
                    messages=messages_input,
                    profile=profile_input,
                    travel_profile=to_planner_profile(travel_profile),
                    saved_places=saved_places_input,
                    mode="edit" if is_edit else "create",
                    current_itinerary=copy.deepcopy(session.snapshot) if is_edit else None,
                    edit_instruction=edit_instruction,
                )

            if plan_request is None:
                return

            async def report(step_key: str, progress: int) -> None:
                await self._update_progress(session_id, step_key, progress)

            try:
                planner = self.planner_factory(self.settings)
                async with asyncio.timeout(self.settings.plan_run_timeout_seconds):
                    outcome = await planner.plan(plan_request, report)

                if isinstance(outcome, Ready):
                    try:
                        validated = validate_itinerary(outcome.itinerary)
                    except ItineraryInvalid:
                        await self._mark_failed(
                            session_id,
                            "invalid_plan",
                            (
                                "I couldn't make that change. Your plan is unchanged."
                                if is_edit
                                else "The plan didn't come out right. Please try again."
                            ),
                            is_edit=is_edit,
                        )
                        return

                    new_snapshot = validated.model_dump(mode="json")
                    async with self.sessionmaker() as db:
                        row = await db.get(PlanningSession, session_id)
                        if row is None:
                            return

                        if is_edit and row.snapshot == new_snapshot:
                            note_text = (
                                outcome.summary
                                or outcome.note
                                or "I couldn't find anything to change for that request."
                            )
                        else:
                            try:
                                await create_version(
                                    db,
                                    row,
                                    new_snapshot,
                                    "edit" if is_edit else "initial",
                                    instruction=edit_instruction if is_edit else None,
                                    summary=outcome.summary,
                                    commit=False,
                                )
                            except AppError as exc:
                                await db.rollback()
                                await self._mark_failed(
                                    session_id,
                                    exc.code,
                                    exc.detail,
                                    is_edit=is_edit,
                                )
                                return
                            default_note = (
                                "Done. Here is the updated plan."
                                if is_edit
                                else "Your plan is ready."
                            )
                            note_text = outcome.summary or outcome.note or default_note

                        row.status = "READY"
                        row.progress = 100
                        row.step = None
                        row.error_code = None
                        row.error_message = None
                        row.finished_at = _utc_now()
                        row.updated_at = _utc_now()
                        db.add(
                            PlanningMessage(
                                session_id=session_id,
                                role="assistant",
                                kind="note",
                                content=note_text[:4000],
                            )
                        )
                        await db.commit()
                    return

                if isinstance(outcome, NeedsInput):
                    async with self.sessionmaker() as db:
                        row = await db.get(PlanningSession, session_id)
                        if row is None:
                            return
                        row.status = "NEEDS_INPUT"
                        row.progress = 0
                        row.step = None
                        row.updated_at = _utc_now()
                        db.add(
                            PlanningMessage(
                                session_id=session_id,
                                role="assistant",
                                kind="question",
                                content=outcome.question[:500],
                            )
                        )
                        await db.commit()
                    return

            except PlannerError as exc:
                await self._mark_failed(
                    session_id,
                    exc.code,
                    exc.friendly_message or "I couldn't make that change. Your plan is unchanged.",
                    is_edit=is_edit,
                )
            except TimeoutError:
                await self._mark_failed(
                    session_id,
                    "timeout",
                    (
                        "I couldn't make that change. Your plan is unchanged."
                        if is_edit
                        else "Planning took too long. Please try again."
                    ),
                    is_edit=is_edit,
                )
            except asyncio.CancelledError:
                try:
                    await self._mark_failed(
                        session_id,
                        "cancelled",
                        (
                            "I couldn't make that change. Your plan is unchanged."
                            if is_edit
                            else "Planning was cancelled."
                        ),
                        add_message=is_edit,
                        is_edit=is_edit,
                    )
                except Exception:
                    pass
                raise
            except Exception:
                logger.exception("Unexpected failure in PlanRunner session_id=%s", session_id)
                await self._mark_failed(
                    session_id,
                    "internal",
                    (
                        "I couldn't make that change. Your plan is unchanged."
                        if is_edit
                        else "Something went wrong while planning. Please try again."
                    ),
                    is_edit=is_edit,
                )
