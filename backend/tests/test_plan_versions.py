import importlib.util
from pathlib import Path
import uuid
import pytest
import sqlalchemy as sa

from app.core.config import Settings
from app.core.errors import AppError
from app.db.base import Base
from app.models.planning import PlanningSession, PlanningVersion
from app.models.profile import Profile
from app.services.planning.fake import FakePlanner
from app.services.planning.repository import create_session
from app.services.planning.runner import PlanRunner
from app.services.planning.versions import (
    create_version,
    get_current_version_info,
    list_versions,
    undo,
)
from tests.conftest import TestSessionLocal


def _minimal_snapshot(title: str, stop_name: str) -> dict:
    return {
        "schema_version": 1,
        "title": title,
        "destination": {"name": "Mysuru", "region": "Karnataka", "country": "India", "lat": 12.2958, "lon": 76.6394},
        "start_date": None,
        "num_days": 1,
        "travelers": 2,
        "currency": "INR",
        "budget": None,
        "days": [
            {
                "day": 1,
                "date": None,
                "title": "Day 1 in Mysuru",
                "summary": "Explore Mysuru",
                "weather": None,
                "route": None,
                "stops": [
                    {
                        "id": "d1s1",
                        "order": 1,
                        "name": stop_name,
                        "category": "sights",
                        "lat": 12.3052,
                        "lon": 76.6552,
                        "start_time": "09:00",
                        "duration_min": 90,
                        "travel_from_prev_min": None,
                        "cost_estimate": 100.0,
                        "cost_kind": "estimated",
                        "notes": None,
                        "place_id": None,
                    }
                ],
            }
        ],
        "warnings": [],
        "assumptions": [],
    }


async def test_initial_version_created_when_runner_finishes_ready(db_session):
    user = Profile(id=uuid.uuid4(), email="ver-init@travio.app")
    db_session.add(user)
    await db_session.commit()
    session = await create_session(db_session, user.id, "2 days in Mysuru")

    settings = Settings(
        planner_backend="fake",
        fake_planner_step_delay_seconds=0.0,
        plan_run_timeout_seconds=5.0,
    )
    runner = PlanRunner(TestSessionLocal, lambda _s: FakePlanner(step_delay_seconds=0), settings)
    runner.start(session.id)
    await runner.wait_idle()

    versions = await list_versions(db_session, session)
    assert len(versions) == 1
    assert versions[0]["version"] == 1
    assert versions[0]["parent_version"] is None
    assert versions[0]["source"] == "initial"


async def test_create_version_numbering_and_undo_stack(db_session):
    user = Profile(id=uuid.uuid4(), email="ver-stack@travio.app")
    db_session.add(user)
    await db_session.flush()
    session = PlanningSession(
        user_id=user.id,
        title="Mysuru",
        status="READY",
        progress=100,
        prompt="2 days in Mysuru",
    )
    db_session.add(session)
    await db_session.commit()

    snap1 = _minimal_snapshot("V1", "Mysuru Palace")
    snap2 = _minimal_snapshot("V2", "Devaraja Market")
    snap3 = _minimal_snapshot("V3", "Chamundi Hills")

    v1 = await create_version(db_session, session, snap1, "initial")
    assert v1.version == 1
    assert v1.parent_version is None

    v2 = await create_version(db_session, session, snap2, "edit", instruction="change 1", summary="To V2")
    assert v2.version == 2
    assert v2.parent_version == 1

    v3 = await create_version(db_session, session, snap3, "edit", instruction="change 2", summary="To V3")
    assert v3.version == 3
    assert v3.parent_version == 2

    # Undo v3 -> v4 == snap2 with parent 1
    v4 = await undo(db_session, session)
    assert v4.version == 4
    assert v4.source == "undo"
    assert v4.parent_version == 1
    assert session.snapshot == snap2
    assert session.snapshot_version == 4

    # Undo v4 -> v5 == snap1 with parent None, can_undo False
    v5 = await undo(db_session, session)
    assert v5.version == 5
    assert v5.source == "undo"
    assert v5.parent_version is None
    assert session.snapshot == snap1
    assert session.snapshot_version == 5
    can_undo_v5, _ = await get_current_version_info(db_session, session)
    assert can_undo_v5 is False

    # Undo again -> 409 nothing_to_undo
    with pytest.raises(AppError) as exc_info:
        await undo(db_session, session)
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "nothing_to_undo"


async def test_edit_after_undo_preserves_stack(db_session):
    user = Profile(id=uuid.uuid4(), email="ver-edit-undo@travio.app")
    db_session.add(user)
    await db_session.flush()
    session = PlanningSession(
        user_id=user.id,
        title="Mysuru",
        status="READY",
        progress=100,
        prompt="2 days in Mysuru",
    )
    db_session.add(session)
    await db_session.commit()

    snap1 = _minimal_snapshot("V1", "Mysuru Palace")
    snap2 = _minimal_snapshot("V2", "Devaraja Market")
    snap4 = _minimal_snapshot("V4", "Brindavan Gardens")

    await create_version(db_session, session, snap1, "initial")
    await create_version(db_session, session, snap2, "edit", summary="To V2")

    # undo (v3 = v1's snapshot, parent None)
    v3 = await undo(db_session, session)
    assert v3.version == 3
    assert v3.snapshot == snap1
    assert v3.parent_version is None

    # edit after undo -> v4 with parent 3
    v4 = await create_version(db_session, session, snap4, "edit", summary="To V4")
    assert v4.version == 4
    assert v4.parent_version == 3

    # undo v4 -> v5 = v3's snapshot (same as v1), parent None, can_undo false
    v5 = await undo(db_session, session)
    assert v5.version == 5
    assert v5.snapshot == snap1
    assert v5.parent_version is None
    can_undo_v5, _ = await get_current_version_info(db_session, session)
    assert can_undo_v5 is False


async def test_create_version_enforces_max_versions(db_session):
    user = Profile(id=uuid.uuid4(), email="ver-limit@travio.app")
    db_session.add(user)
    await db_session.flush()
    session = PlanningSession(
        user_id=user.id,
        title="Goa",
        status="READY",
        progress=100,
        prompt="2 days in Goa",
    )
    db_session.add(session)
    await db_session.commit()

    snap = _minimal_snapshot("Trip", "Fort Aguada")
    await create_version(db_session, session, snap, "initial", max_versions=3)
    await create_version(db_session, session, snap, "edit", max_versions=3)
    await create_version(db_session, session, snap, "edit", max_versions=3)

    with pytest.raises(AppError) as exc_info:
        await create_version(db_session, session, snap, "edit", max_versions=3)
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "too_many_versions"


def test_migration_0004_backfill_initial_versions():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0004_plan_versions.py"
    )
    spec = importlib.util.spec_from_file_location("migration_0004", migration_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    engine = sa.create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    user_id = uuid.uuid4()
    ready_session_id = uuid.uuid4()
    empty_session_id = uuid.uuid4()
    snap = _minimal_snapshot("Backfilled Trip", "Palace")

    with engine.begin() as conn:
        conn.execute(
            sa.insert(Profile.__table__).values(id=user_id, email="backfill@travio.app", currency="INR")
        )
        conn.execute(
            sa.insert(PlanningSession.__table__).values(
                id=ready_session_id,
                user_id=user_id,
                title="Ready Session",
                status="READY",
                progress=100,
                prompt="2 days in Mysuru",
                snapshot=snap,
                snapshot_version=1,
            )
        )
        conn.execute(
            sa.insert(PlanningSession.__table__).values(
                id=empty_session_id,
                user_id=user_id,
                title="Pending Session",
                status="PENDING",
                progress=0,
                prompt="2 days in Goa",
                snapshot=None,
                snapshot_version=0,
            )
        )

        inserted = mod.backfill_initial_versions(conn)
        assert inserted == 1

        # Running backfill a second time inserts 0 rows
        inserted_again = mod.backfill_initial_versions(conn)
        assert inserted_again == 0

        rows = conn.execute(sa.select(PlanningVersion.__table__)).fetchall()
        assert len(rows) == 1
        assert rows[0].session_id == ready_session_id
        assert rows[0].version == 1
        assert rows[0].parent_version is None
        assert rows[0].source == "initial"
        assert rows[0].snapshot == snap
