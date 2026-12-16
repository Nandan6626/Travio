import asyncio
from datetime import datetime, timedelta, timezone
import uuid
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.models.planning import PlanningMessage, PlanningSession
from app.models.profile import Profile
from app.schemas.itinerary import validate_itinerary
from app.services.planning.base import (
    PlanRequest,
    PlanResult,
    Planner,
    PlannerError,
    ProgressReporter,
)
from app.services.planning.fake import FakePlanner
from app.services.planning.repository import create_session
from app.services.planning.runner import PlanRunner
from tests.conftest import TestSessionLocal


def _test_settings(**overrides) -> Settings:
    defaults = {
        "planner_backend": "fake",
        "plan_max_concurrent_runs": 3,
        "plan_max_active_per_user": 2,
        "plan_run_timeout_seconds": 5.0,
        "plan_stale_after_minutes": 10,
        "fake_planner_step_delay_seconds": 0.0,
    }
    defaults.update(overrides)
    return Settings(**defaults)


async def _seed_user_and_session(db_session, prompt: str) -> tuple[Profile, PlanningSession]:
    user = Profile(id=uuid.uuid4(), email=f"{uuid.uuid4().hex[:8]}@travio.app")
    db_session.add(user)
    await db_session.commit()
    session = await create_session(db_session, user.id, prompt)
    return user, session


async def _fetch_session(session_id: uuid.UUID) -> PlanningSession:
    async with TestSessionLocal() as db:
        result = await db.execute(
            select(PlanningSession)
            .options(selectinload(PlanningSession.messages))
            .where(PlanningSession.id == session_id)
        )
        return result.scalar_one()


async def test_runner_completes_ready_session(db_session):
    _, session = await _seed_user_and_session(db_session, "2 days in Hampi")
    runner = PlanRunner(
        TestSessionLocal,
        lambda _s: FakePlanner(step_delay_seconds=0),
        _test_settings(),
    )

    runner.start(session.id)
    await runner.wait_idle()

    updated = await _fetch_session(session.id)
    assert updated.status == "READY"
    assert updated.progress == 100
    assert updated.step is None
    assert updated.attempt == 1
    assert updated.snapshot_version == 1
    assert updated.snapshot is not None
    validate_itinerary(updated.snapshot)
    assert any(m.role == "assistant" and m.kind == "note" for m in updated.messages)
    assert updated.updated_at > updated.created_at


async def test_runner_updates_timestamp_on_run(db_session):
    _, session = await _seed_user_and_session(db_session, "2 days in Goa")
    await asyncio.sleep(0.01)
    runner = PlanRunner(
        TestSessionLocal,
        lambda _s: FakePlanner(step_delay_seconds=0),
        _test_settings(),
    )

    runner.start(session.id)
    await runner.wait_idle()

    updated = await _fetch_session(session.id)
    assert updated.status == "READY"
    assert updated.updated_at > updated.created_at


async def test_runner_saves_needs_input_question(db_session):
    _, session = await _seed_user_and_session(db_session, "Weekend trip")
    runner = PlanRunner(
        TestSessionLocal,
        lambda _s: FakePlanner(step_delay_seconds=0),
        _test_settings(),
    )

    runner.start(session.id)
    await runner.wait_idle()

    updated = await _fetch_session(session.id)
    assert updated.status == "NEEDS_INPUT"
    assert updated.snapshot is None
    questions = [m for m in updated.messages if m.kind == "question"]
    assert len(questions) == 1
    assert "city" in questions[0].content.lower()


async def test_runner_handles_planner_error(db_session):
    class FailingPlanner(Planner):
        async def plan(self, request: PlanRequest, report: ProgressReporter) -> PlanResult:
            raise PlannerError("bad_city", "Please choose another city.")

    _, session = await _seed_user_and_session(db_session, "Unknown city")
    runner = PlanRunner(TestSessionLocal, lambda _s: FailingPlanner(), _test_settings())

    runner.start(session.id)
    await runner.wait_idle()

    updated = await _fetch_session(session.id)
    assert updated.status == "FAILED"
    assert updated.error_code == "bad_city"
    assert updated.error_message == "Please choose another city."
    assert any(m.kind == "error" for m in updated.messages)


async def test_runner_hides_unexpected_exception_details(db_session):
    class SecretCrashingPlanner(Planner):
        async def plan(self, request: PlanRequest, report: ProgressReporter) -> PlanResult:
            raise RuntimeError("SECRET_DB_PASSWORD_LEAK")

    _, session = await _seed_user_and_session(db_session, "2 days in Goa")
    runner = PlanRunner(TestSessionLocal, lambda _s: SecretCrashingPlanner(), _test_settings())

    runner.start(session.id)
    await runner.wait_idle()

    updated = await _fetch_session(session.id)
    assert updated.status == "FAILED"
    assert updated.error_code == "internal"
    assert "SECRET_DB_PASSWORD_LEAK" not in (updated.error_message or "")
    for msg in updated.messages:
        assert "SECRET_DB_PASSWORD_LEAK" not in msg.content


async def test_runner_marks_timed_out_run_failed(db_session):
    class SlowPlanner(Planner):
        async def plan(self, request: PlanRequest, report: ProgressReporter) -> PlanResult:
            await asyncio.sleep(1.0)
            raise AssertionError("Should have timed out")

    _, session = await _seed_user_and_session(db_session, "2 days in Goa")
    runner = PlanRunner(
        TestSessionLocal,
        lambda _s: SlowPlanner(),
        _test_settings(plan_run_timeout_seconds=0.05),
    )

    runner.start(session.id)
    await runner.wait_idle()

    updated = await _fetch_session(session.id)
    assert updated.status == "FAILED"
    assert updated.error_code == "timeout"
    assert "too long" in (updated.error_message or "").lower()


async def test_runner_respects_concurrency_limit(db_session):
    active_now = 0
    max_observed = 0

    class TrackingPlanner(Planner):
        async def plan(self, request: PlanRequest, report: ProgressReporter) -> PlanResult:
            nonlocal active_now, max_observed
            active_now += 1
            max_observed = max(max_observed, active_now)
            await asyncio.sleep(0.05)
            active_now -= 1
            return await FakePlanner(step_delay_seconds=0).plan(request, report)

    sessions = []
    for idx in range(4):
        _, session = await _seed_user_and_session(db_session, f"2 days in Goa #{idx}")
        sessions.append(session)

    runner = PlanRunner(
        TestSessionLocal,
        lambda _s: TrackingPlanner(),
        _test_settings(plan_max_concurrent_runs=2),
    )

    for session in sessions:
        runner.start(session.id)
    await runner.wait_idle()

    assert max_observed <= 2
    assert max_observed == 2


async def test_runner_recovers_stale_sessions(db_session):
    user = Profile(id=uuid.uuid4(), email="stale@travio.app")
    db_session.add(user)
    await db_session.commit()

    stale_time = datetime.now(timezone.utc) - timedelta(minutes=20)
    fresh_time = datetime.now(timezone.utc)

    stale_running = PlanningSession(
        user_id=user.id,
        title="Stale running",
        status="RUNNING",
        progress=35,
        prompt="3 days in Goa",
        created_at=stale_time,
        updated_at=stale_time,
    )
    stale_pending = PlanningSession(
        user_id=user.id,
        title="Stale pending",
        status="PENDING",
        progress=0,
        prompt="3 days in Mysuru",
        created_at=stale_time,
        updated_at=stale_time,
    )
    fresh_running = PlanningSession(
        user_id=user.id,
        title="Fresh running",
        status="RUNNING",
        progress=10,
        prompt="3 days in Jaipur",
        created_at=fresh_time,
        updated_at=fresh_time,
    )
    db_session.add_all([stale_running, stale_pending, fresh_running])
    await db_session.commit()

    runner = PlanRunner(
        TestSessionLocal,
        lambda _s: FakePlanner(step_delay_seconds=0),
        _test_settings(plan_stale_after_minutes=10),
    )
    recovered = await runner.recover_stale()

    assert recovered == 2
    refreshed_stale_running = await _fetch_session(stale_running.id)
    refreshed_stale_pending = await _fetch_session(stale_pending.id)
    refreshed_fresh = await _fetch_session(fresh_running.id)

    assert refreshed_stale_running.status == "FAILED"
    assert refreshed_stale_running.error_code == "interrupted"
    assert refreshed_stale_pending.status == "FAILED"
    assert refreshed_fresh.status == "RUNNING"
