import asyncio
import uuid
import pytest

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.main import app
from app.services.planning.base import PlanRequest, PlanResult, Planner, ProgressReporter
from app.services.planning.factory import get_planner
from app.services.planning.runner import PlanRunner
from tests.conftest import TestSessionLocal


@pytest.fixture
def edit_runner(monkeypatch):
    monkeypatch.setenv("FAKE_PLANNER_STEP_DELAY_SECONDS", "0")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    runner = PlanRunner(TestSessionLocal, get_planner, get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: runner
    yield runner
    _plan_generate_limiter._buckets.clear()
    app.dependency_overrides.pop(get_plan_runner, None)


def _auth(make_token, user_id: str | None = None, email: str = "editor@travio.app") -> dict:
    sub = user_id or str(uuid.uuid4())
    return {"Authorization": f"Bearer {make_token(sub=sub, email=email)}"}


async def _create_ready(client, headers, runner, prompt: str = "2 days in Mysuru") -> dict:
    gen = await client.post("/api/v1/plan/generate", headers=headers, json={"prompt": prompt})
    assert gen.status_code == 202
    session_id = gen.json()["session_id"]
    await runner.wait_idle()
    detail = await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "READY"
    return body


async def test_edit_versions_and_undo_end_to_end(client, make_token, edit_runner):
    headers = _auth(make_token)
    other_headers = _auth(make_token, email="stranger@travio.app")

    v1_detail = await _create_ready(client, headers, edit_runner)
    session_id = v1_detail["id"]
    assert v1_detail["current_version"] == 1
    assert v1_detail["can_undo"] is False

    # Save plan to a trip at version 1
    applied = await client.post(
        f"/api/v1/plan/sessions/{session_id}/apply",
        headers=headers,
        json={"target": "new", "new_trip": {"title": "Saved Mysuru"}},
    )
    assert applied.status_code == 200

    # Edit via POST /messages
    edit_resp = await client.post(
        f"/api/v1/plan/sessions/{session_id}/messages",
        headers=headers,
        json={"content": "remove Devaraja Market"},
    )
    assert edit_resp.status_code == 202
    await edit_runner.wait_idle()

    v2_detail = (await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)).json()
    assert v2_detail["status"] == "READY"
    assert v2_detail["current_version"] == 2
    assert v2_detail["snapshot_version"] == 2
    assert v2_detail["can_undo"] is True
    assert v2_detail["last_change_summary"] == "Removed Devaraja Market from day 1."
    assert v2_detail["applied_snapshot_version"] == 1  # Stays at old version so UI offers Update trip
    assert all(
        "Devaraja Market" not in s["name"]
        for d in v2_detail["snapshot"]["days"]
        for s in d["stops"]
    )
    assert v2_detail["messages"][-1]["kind"] == "note"
    assert v2_detail["messages"][-1]["content"] == "Removed Devaraja Market from day 1."
    assert any(m["kind"] == "edit" and m["content"] == "remove Devaraja Market" for m in v2_detail["messages"])

    # List versions (newest first, no snapshot key)
    ver_list_resp = await client.get(f"/api/v1/plan/sessions/{session_id}/versions", headers=headers)
    assert ver_list_resp.status_code == 200
    versions = ver_list_resp.json()
    assert [v["version"] for v in versions] == [2, 1]
    assert versions[0]["source"] == "edit"
    assert versions[0]["instruction"] == "remove Devaraja Market"
    assert "snapshot" not in versions[0]

    # Get historical snapshot version 1
    ver1_resp = await client.get(f"/api/v1/plan/sessions/{session_id}/versions/1", headers=headers)
    assert ver1_resp.status_code == 200
    assert ver1_resp.json()["version"] == 1
    assert ver1_resp.json()["snapshot"] == v1_detail["snapshot"]

    assert (await client.get(f"/api/v1/plan/sessions/{session_id}/versions/99", headers=headers)).status_code == 404

    # Other user gets 404 on versions and undo
    assert (await client.get(f"/api/v1/plan/sessions/{session_id}/versions", headers=other_headers)).status_code == 404
    assert (await client.get(f"/api/v1/plan/sessions/{session_id}/versions/1", headers=other_headers)).status_code == 404
    assert (await client.post(f"/api/v1/plan/sessions/{session_id}/undo", headers=other_headers)).status_code == 404

    # Undo -> version 3 equals version 1, can_undo False
    undo_resp = await client.post(f"/api/v1/plan/sessions/{session_id}/undo", headers=headers)
    assert undo_resp.status_code == 200
    v3_detail = undo_resp.json()
    assert v3_detail["current_version"] == 3
    assert v3_detail["snapshot"] == v1_detail["snapshot"]
    assert v3_detail["can_undo"] is False
    assert v3_detail["messages"][-1]["content"] == "Undid the last change."


async def test_failed_edit_keeps_ready_and_snapshot_and_blocks_while_running(
    client, make_token, edit_runner
):
    headers = _auth(make_token)
    v1_detail = await _create_ready(client, headers, edit_runner)
    session_id = v1_detail["id"]

    gate = asyncio.Event()

    class FailingOrSlowPlanner(Planner):
        def __init__(self, should_fail: bool) -> None:
            self.should_fail = should_fail

        async def plan(self, request: PlanRequest, report: ProgressReporter) -> PlanResult:
            if not self.should_fail:
                await gate.wait()
            raise RuntimeError("boom during edit")

    # 1. Failing edit keeps READY + original snapshot
    fail_runner = PlanRunner(TestSessionLocal, lambda _s: FailingOrSlowPlanner(True), get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: fail_runner

    resp = await client.post(
        f"/api/v1/plan/sessions/{session_id}/messages",
        headers=headers,
        json={"content": "swap day 1 and day 2"},
    )
    assert resp.status_code == 202
    await fail_runner.wait_idle()

    after_fail = (await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)).json()
    assert after_fail["status"] == "READY"
    assert after_fail["current_version"] == 1
    assert after_fail["snapshot"] == v1_detail["snapshot"]
    assert after_fail["messages"][-1]["kind"] == "error"
    assert after_fail["messages"][-1]["content"] == "I couldn't make that change. Your plan is unchanged."

    # 2. While RUNNING, edit and undo return 409
    slow_runner = PlanRunner(TestSessionLocal, lambda _s: FailingOrSlowPlanner(False), get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: slow_runner

    resp2 = await client.post(
        f"/api/v1/plan/sessions/{session_id}/messages",
        headers=headers,
        json={"content": "Make day 1 more relaxed"},
    )
    assert resp2.status_code == 202
    await asyncio.sleep(0.02)

    assert (
        await client.post(
            f"/api/v1/plan/sessions/{session_id}/messages",
            headers=headers,
            json={"content": "Another edit"},
        )
    ).status_code == 409
    assert (
        await client.post(f"/api/v1/plan/sessions/{session_id}/undo", headers=headers)
    ).status_code == 409

    gate.set()
    await slow_runner.wait_idle()
