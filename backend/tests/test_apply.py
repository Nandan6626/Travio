import uuid
import httpx
from httpx import ASGITransport
import pytest
from sqlalchemy import func, select

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.db.session import get_db
from app.main import app
from app.models.planning import PlanningSession
from app.models.profile import Profile
from app.models.trip import Trip, TripDay, TripItem, TripMember
from app.services.planning.factory import get_planner
from app.services.planning.runner import PlanRunner
from app.services.trips import apply as apply_module
from tests.conftest import TestSessionLocal


@pytest.fixture
def fast_runner(monkeypatch):
    monkeypatch.setenv("FAKE_PLANNER_STEP_DELAY_SECONDS", "0")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    runner = PlanRunner(TestSessionLocal, get_planner, get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: runner
    yield runner
    _plan_generate_limiter._buckets.clear()
    app.dependency_overrides.pop(get_plan_runner, None)


async def _create_ready_session(client, headers, runner, prompt="3 days in Goa for 4 friends") -> dict:
    gen = await client.post("/api/v1/plan/generate", headers=headers, json={"prompt": prompt})
    assert gen.status_code == 202
    session_id = gen.json()["session_id"]
    await runner.wait_idle()
    detail = await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)
    assert detail.status_code == 200
    data = detail.json()
    assert data["status"] == "READY"
    return data


async def test_apply_to_new_trip_blocks_reapply_and_allows_after_delete(
    client, make_token, fast_runner
):
    headers = {"Authorization": f"Bearer {make_token(email='apply@travio.app')}"}
    plan = await _create_ready_session(client, headers, fast_runner)
    session_id = plan["id"]

    # 1. Apply to new trip
    resp = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=headers,
        json={
            "target": "new",
            "new_trip": {"title": "Goa Getaway", "start_date": "2026-12-25"},
        },
    )
    assert resp.status_code == 200
    applied = resp.json()
    assert applied["created"] is True
    assert applied["days_added"] == 3
    assert applied["items_added"] == 9
    assert applied["replaced_days"] == []
    trip_id = applied["trip_id"]

    # Verify session reflects applied_trip_id and applied_snapshot_version
    updated_plan = (await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)).json()
    assert updated_plan["applied_trip_id"] == trip_id
    assert updated_plan["applied_snapshot_version"] == 1
    assert updated_plan["applied_at"] is not None

    # Verify trip detail copied stops, dates, routes, weather
    trip_detail = (await client.get(f"/api/v1/trips/{trip_id}", headers=headers)).json()
    assert trip_detail["title"] == "Goa Getaway"
    assert trip_detail["travelers"] == 4
    assert [d["date"] for d in trip_detail["days"]] == ["2026-12-25", "2026-12-26", "2026-12-27"]
    assert trip_detail["days"][0]["route"]["source"] == "estimate"
    assert trip_detail["days"][0]["weather"]["source"] == "estimate"
    assert len(trip_detail["days"][0]["items"]) == 3

    # 2. Second apply of the same snapshot_version -> 409 already_applied
    dup = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=headers,
        json={"target": "new"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "already_applied"
    assert dup.json()["trip_id"] == trip_id

    # 8. After deleting trip, applying again works
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=headers)).status_code == 204
    reapply = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=headers,
        json={"target": "new"},
    )
    assert reapply.status_code == 200
    assert reapply.json()["created"] is True
    assert reapply.json()["trip_id"] != trip_id


async def test_apply_to_existing_trip_conflicts_and_replace_days(
    client, make_token, db_session, fast_runner
):
    user_id = str(uuid.uuid4())
    headers = {"Authorization": f"Bearer {make_token(sub=user_id, email='existing@travio.app')}"}
    plan = await _create_ready_session(client, headers, fast_runner, "3 days in Mysuru")
    session_id = plan["id"]

    # Seed existing trip with days 1, 2, 5
    create_resp = await client.post(
        "/api/v1/trips", headers=headers, json={"title": "Existing Karnataka Trip"}
    )
    trip_id = create_resp.json()["id"]
    uid = uuid.UUID(trip_id)
    d1 = TripDay(trip_id=uid, day_number=1, title="Old Day 1")
    d2 = TripDay(trip_id=uid, day_number=2, title="Old Day 2")
    d5 = TripDay(trip_id=uid, day_number=5, title="Kept Day 5")
    db_session.add_all([d1, d2, d5])
    await db_session.flush()
    db_session.add_all(
        [
            TripItem(day_id=d1.id, position=1, name="Old Stop 1", category="sights", lat=12.1, lon=76.1),
            TripItem(day_id=d2.id, position=1, name="Old Stop 2", category="sights", lat=12.2, lon=76.2),
            TripItem(day_id=d5.id, position=1, name="Kept Stop 5", category="sights", lat=12.5, lon=76.5),
        ]
    )
    trip_row = await db_session.get(Trip, uid)
    assert trip_row is not None
    trip_row.num_days = 5
    await db_session.commit()

    # 3. on_conflict="fail" -> 409 day_conflict with [1, 2] and nothing changed
    conflict_resp = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=headers,
        json={"target": "existing", "trip_id": trip_id, "on_conflict": "fail"},
    )
    assert conflict_resp.status_code == 409
    assert conflict_resp.json()["code"] == "day_conflict"
    assert conflict_resp.json()["conflicting_days"] == [1, 2]

    before_detail = (await client.get(f"/api/v1/trips/{trip_id}", headers=headers)).json()
    assert [d["title"] for d in before_detail["days"]] == ["Old Day 1", "Old Day 2", "Kept Day 5"]
    assert len(before_detail["days"]) == 3
    assert sum(len(d["items"]) for d in before_detail["days"]) == 3

    # 4. replace_days -> replaces 1-2, adds 3, keeps 5 untouched, num_days = 5
    replace_resp = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=headers,
        json={"target": "existing", "trip_id": trip_id, "on_conflict": "replace_days"},
    )
    assert replace_resp.status_code == 200
    rep = replace_resp.json()
    assert rep["created"] is False
    assert rep["replaced_days"] == [1, 2]
    assert rep["days_added"] == 3

    after_detail = (await client.get(f"/api/v1/trips/{trip_id}", headers=headers)).json()
    assert after_detail["num_days"] == 5
    assert [d["day_number"] for d in after_detail["days"]] == [1, 2, 3, 5]
    assert after_detail["days"][0]["title"] != "Old Day 1"
    assert after_detail["days"][3]["title"] == "Kept Day 5"


async def test_apply_rejects_not_ready_and_enforces_access_and_atomicity(
    make_token, db_session, client, monkeypatch
):
    owner_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    stranger_id = uuid.uuid4()

    db_session.add_all(
        [
            Profile(id=owner_id, email="own@travio.app"),
            Profile(id=viewer_id, email="view@travio.app"),
            Profile(id=stranger_id, email="str@travio.app"),
        ]
    )
    await db_session.flush()

    not_ready = PlanningSession(
        user_id=owner_id,
        title="Pending",
        status="NEEDS_INPUT",
        progress=0,
        prompt="Trip",
        snapshot=None,
    )
    viewer_ready = PlanningSession(
        user_id=viewer_id,
        title="Viewer Plan",
        status="READY",
        progress=100,
        prompt="2 days in Goa",
        snapshot={
            "schema_version": 1,
            "title": "2-day trip to Goa",
            "destination": {"name": "Goa", "region": "Goa", "country": "India", "lat": 15.29, "lon": 74.12},
            "num_days": 1,
            "travelers": 2,
            "currency": "INR",
            "days": [
                {
                    "day": 1,
                    "title": "Day 1",
                    "summary": "Goa",
                    "stops": [
                        {
                            "id": "d1s1",
                            "order": 1,
                            "name": "Fort Aguada",
                            "category": "sights",
                            "lat": 15.49,
                            "lon": 73.77,
                        }
                    ],
                }
            ],
            "warnings": [],
            "assumptions": [],
        },
        snapshot_version=1,
    )
    shared_trip = Trip(owner_id=owner_id, title="View Only Trip", num_days=0, travelers=2)
    db_session.add_all([not_ready, viewer_ready, shared_trip])
    await db_session.flush()
    db_session.add_all(
        [
            TripMember(trip_id=shared_trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=shared_trip.id, user_id=viewer_id, role="VIEWER"),
        ]
    )
    await db_session.commit()
    not_ready_id = not_ready.id
    viewer_ready_id = viewer_ready.id
    shared_trip_id = shared_trip.id

    owner_h = {"Authorization": f"Bearer {make_token(sub=str(owner_id), email='own@travio.app')}"}
    viewer_h = {"Authorization": f"Bearer {make_token(sub=str(viewer_id), email='view@travio.app')}"}
    stranger_h = {"Authorization": f"Bearer {make_token(sub=str(stranger_id), email='str@travio.app')}"}

    # 5. Not READY -> 409 not_ready
    nr_resp = await client.post(
        f"/api/v1/plan/sessions/{not_ready_id}/apply",
        headers=owner_h,
        json={"target": "new"},
    )
    assert nr_resp.status_code == 409
    assert nr_resp.json()["code"] == "not_ready"

    # 6. Other user's session -> 404; VIEWER target trip -> 403; stranger trip -> 404
    assert (
        await client.post(
            f"/api/v1/plan/sessions/{viewer_ready_id}/apply",
            headers=stranger_h,
            json={"target": "new"},
        )
    ).status_code == 404

    assert (
        await client.post(
            f"/api/v1/plan/sessions/{viewer_ready_id}/apply",
            headers=viewer_h,
            json={"target": "existing", "trip_id": str(shared_trip_id)},
        )
    ).status_code == 403

    assert (
        await client.post(
            f"/api/v1/plan/sessions/{viewer_ready_id}/apply",
            headers=viewer_h,
            json={"target": "existing", "trip_id": str(uuid.uuid4())},
        )
    ).status_code == 404

    # 7. Atomicity check: fail mid-copy -> 500 safe error & full rollback
    orig_insert = apply_module._insert_day_with_items

    async def boom(*args, **kwargs):
        await orig_insert(*args, **kwargs)
        raise RuntimeError("boom during copy")

    monkeypatch.setattr(apply_module, "_insert_day_with_items", boom)

    async def override_db():
        try:
            yield db_session
        except Exception:
            await db_session.rollback()
            raise

    app.dependency_overrides[get_db] = override_db
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://testserver",
        ) as err_client:
            fail_resp = await err_client.post(
                f"/api/v1/plan/sessions/{viewer_ready_id}/apply",
                headers=viewer_h,
                json={"target": "new", "new_trip": {"title": "Should Rollback"}},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert fail_resp.status_code == 500
    assert fail_resp.json()["detail"] == "Internal server error"

    trip_count = (await db_session.execute(select(func.count()).select_from(Trip))).scalar_one()
    day_count = (await db_session.execute(select(func.count()).select_from(TripDay))).scalar_one()
    item_count = (await db_session.execute(select(func.count()).select_from(TripItem))).scalar_one()
    assert trip_count == 1  # only shared_trip exists
    assert day_count == 0
    assert item_count == 0

    refreshed_sess = await db_session.get(PlanningSession, viewer_ready_id)
    assert refreshed_sess is not None
    assert refreshed_sess.applied_trip_id is None


async def test_apply_to_existing_trip_allows_editor_and_blocks_reapply_after_replace(
    client, make_token, db_session, fast_runner
):
    owner_id = uuid.uuid4()
    editor_id = uuid.uuid4()
    db_session.add_all(
        [
            Profile(id=owner_id, email="trip-own@travio.app"),
            Profile(id=editor_id, email="trip-ed@travio.app"),
        ]
    )
    await db_session.flush()

    trip = Trip(owner_id=owner_id, title="Shared Existing Trip", num_days=1, travelers=2)
    db_session.add(trip)
    await db_session.flush()
    db_session.add_all(
        [
            TripMember(trip_id=trip.id, user_id=owner_id, role="OWNER"),
            TripMember(trip_id=trip.id, user_id=editor_id, role="EDITOR"),
            TripDay(trip_id=trip.id, day_number=1, title="Existing Day 1"),
        ]
    )
    await db_session.commit()
    trip_id = str(trip.id)

    editor_h = {"Authorization": f"Bearer {make_token(sub=str(editor_id), email='trip-ed@travio.app')}"}
    plan = await _create_ready_session(client, editor_h, fast_runner, "2 days in Mysuru")
    session_id = plan["id"]

    # Day 1 already exists -> 409 day_conflict
    conflict = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=editor_h,
        json={"target": "existing", "trip_id": trip_id, "on_conflict": "fail"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "day_conflict"
    assert conflict.json()["conflicting_days"] == [1]

    # Editor can replace conflicting days and apply successfully
    applied = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=editor_h,
        json={"target": "existing", "trip_id": trip_id, "on_conflict": "replace_days"},
    )
    assert applied.status_code == 200
    body = applied.json()
    assert body["created"] is False
    assert body["replaced_days"] == [1]
    assert body["days_added"] == 2

    # Second apply of same plan version -> 409 already_applied
    dup = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=editor_h,
        json={"target": "existing", "trip_id": trip_id, "on_conflict": "replace_days"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "already_applied"
