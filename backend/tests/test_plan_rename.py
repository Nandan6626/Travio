import uuid
import pytest

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.main import app
from app.services.planning.factory import get_planner
from app.services.planning.runner import PlanRunner
from tests.conftest import TestSessionLocal


@pytest.fixture
def plan_rename_runner(monkeypatch):
    monkeypatch.setenv("FAKE_PLANNER_STEP_DELAY_SECONDS", "0")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    runner = PlanRunner(TestSessionLocal, get_planner, get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: runner
    yield runner
    _plan_generate_limiter._buckets.clear()
    app.dependency_overrides.pop(get_plan_runner, None)


async def test_rename_plan_and_summary_metadata(client, make_token, plan_rename_runner):
    owner_h = {"Authorization": f"Bearer {make_token(email='ren1@travio.app')}"}
    other_h = {"Authorization": f"Bearer {make_token(email='ren2@travio.app')}"}

    # Unauthenticated -> 401
    assert (
        await client.patch(
            f"/api/v1/plan/sessions/{uuid.uuid4()}",
            json={"title": "Test"},
        )
    ).status_code == 401

    gen = await client.post(
        "/api/v1/plan/generate",
        headers=owner_h,
        json={"prompt": "2 days in Goa"},
    )
    assert gen.status_code == 202
    session_id = gen.json()["session_id"]

    # Rename allowed while PENDING
    ren_pending = await client.patch(
        f"/api/v1/plan/sessions/{session_id}",
        headers=owner_h,
        json={"title": "  Beach Escape  "},
    )
    assert ren_pending.status_code == 200
    assert ren_pending.json()["title"] == "Beach Escape"

    await plan_rename_runner.wait_idle()

    # Apply to trip so applied_trip_title populates
    apply_resp = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=owner_h,
        json={"target": "new", "new_trip": {"title": "Goa Getaway"}},
    )
    assert apply_resp.status_code == 200
    trip_id = apply_resp.json()["trip_id"]

    list_resp = await client.get("/api/v1/plan/sessions", headers=owner_h)
    assert list_resp.status_code == 200
    summary = list_resp.json()["sessions"][0]
    assert summary["title"] == "Beach Escape"
    assert summary["destination_name"] == "Goa"
    assert summary["num_days"] == 2
    assert summary["current_version"] == 1
    assert summary["applied_trip_title"] == "Goa Getaway"

    # Validation 422 checks
    for bad in ["", "   ", "x" * 121, "Bad\nTitle"]:
        assert (
            await client.patch(
                f"/api/v1/plan/sessions/{session_id}",
                headers=owner_h,
                json={"title": bad},
            )
        ).status_code == 422

    # Other user gets 404
    assert (
        await client.patch(
            f"/api/v1/plan/sessions/{session_id}",
            headers=other_h,
            json={"title": "Stolen"},
        )
    ).status_code == 404

    # Deleting the trip nulls applied_trip_title in plan summary
    assert (await client.delete(f"/api/v1/trips/{trip_id}", headers=owner_h)).status_code == 204
    after_del = (await client.get("/api/v1/plan/sessions", headers=owner_h)).json()["sessions"][0]
    assert after_del["applied_trip_id"] is None
    assert after_del["applied_trip_title"] is None
