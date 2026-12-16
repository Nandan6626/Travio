import asyncio
import uuid
import pytest

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.main import app
from app.models.planning import PlanningSession
from app.models.profile import Profile
from app.schemas.itinerary import validate_itinerary
from app.services.planning.base import PlanRequest, PlanResult, Planner, ProgressReporter
from app.services.planning.factory import get_planner
from app.services.planning.runner import PlanRunner
from tests.conftest import TestSessionLocal


@pytest.fixture
def plan_runner(monkeypatch):
    monkeypatch.setenv("FAKE_PLANNER_STEP_DELAY_SECONDS", "0")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    runner = PlanRunner(TestSessionLocal, get_planner, get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: runner
    yield runner
    _plan_generate_limiter._buckets.clear()
    app.dependency_overrides.pop(get_plan_runner, None)


def _auth_headers(make_token, user_id: str | None = None, email: str = "traveler@travio.app") -> dict:
    sub = user_id or str(uuid.uuid4())
    token = make_token(sub=sub, email=email)
    return {"Authorization": f"Bearer {token}"}


async def test_plan_endpoints_require_auth(client):
    session_id = uuid.uuid4()
    responses = [
        await client.post("/api/v1/plan/generate", json={"prompt": "3 days in Goa"}),
        await client.get("/api/v1/plan/sessions"),
        await client.get(f"/api/v1/plan/sessions/{session_id}"),
        await client.post(
            f"/api/v1/plan/sessions/{session_id}/messages",
            json={"content": "Goa"},
        ),
        await client.post(f"/api/v1/plan/sessions/{session_id}/undo"),
        await client.get(f"/api/v1/plan/sessions/{session_id}/versions"),
        await client.get(f"/api/v1/plan/sessions/{session_id}/versions/1"),
        await client.delete(f"/api/v1/plan/sessions/{session_id}"),
    ]
    for resp in responses:
        assert resp.status_code == 401


async def test_generate_and_poll_ready_flow(client, make_token, plan_runner):
    headers = _auth_headers(make_token)
    gen_resp = await client.post(
        "/api/v1/plan/generate",
        headers=headers,
        json={"prompt": "2 days in Mysuru"},
    )
    assert gen_resp.status_code == 202
    body = gen_resp.json()
    session_id = body["session_id"]
    assert body["status"] == "PENDING"
    assert body["poll_after_ms"] == 2000
    assert gen_resp.headers["Location"] == f"/api/v1/plan/sessions/{session_id}"

    await plan_runner.wait_idle()

    detail_resp = await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)
    assert detail_resp.status_code == 200
    assert detail_resp.headers.get("Cache-Control") == "no-store"
    detail = detail_resp.json()
    assert detail["status"] == "READY"
    assert detail["progress"] == 100
    assert detail["step"] is None
    assert detail["poll_after_ms"] is None
    assert detail["snapshot_version"] == 1
    itinerary = validate_itinerary(detail["snapshot"])
    assert itinerary.destination.name == "Mysuru"
    assert len(detail["messages"]) == 2
    assert [m["kind"] for m in detail["messages"]] == ["prompt", "note"]


async def test_needs_input_then_answer_completes_plan(client, make_token, plan_runner):
    headers = _auth_headers(make_token)
    gen_resp = await client.post(
        "/api/v1/plan/generate",
        headers=headers,
        json={"prompt": "Plan a 3 day trip"},
    )
    assert gen_resp.status_code == 202
    session_id = gen_resp.json()["session_id"]

    await plan_runner.wait_idle()
    paused = (await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)).json()
    assert paused["status"] == "NEEDS_INPUT"
    assert paused["poll_after_ms"] is None
    assert [m["kind"] for m in paused["messages"]] == ["prompt", "question"]

    answer_resp = await client.post(
        f"/api/v1/plan/sessions/{session_id}/messages",
        headers=headers,
        json={"content": "Varanasi"},
    )
    assert answer_resp.status_code == 202
    assert answer_resp.headers["Location"] == f"/api/v1/plan/sessions/{session_id}"

    await plan_runner.wait_idle()
    done = (await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)).json()
    assert done["status"] == "READY"
    assert done["snapshot"]["destination"]["name"] == "Varanasi"
    assert [m["kind"] for m in done["messages"]] == ["prompt", "question", "answer", "note"]


async def test_cannot_answer_failed_or_running_session(client, make_token, plan_runner, db_session):
    user_id = uuid.uuid4()
    headers = _auth_headers(make_token, user_id=str(user_id), email="failed@travio.app")
    db_session.add(Profile(id=user_id, email="failed@travio.app"))
    await db_session.flush()
    failed_sess = PlanningSession(
        user_id=user_id,
        title="Failed Trip",
        status="FAILED",
        progress=0,
        prompt="2 days in Atlantis",
    )
    db_session.add(failed_sess)
    await db_session.commit()
    failed_id = failed_sess.id

    failed_msg_resp = await client.post(
        f"/api/v1/plan/sessions/{failed_id}/messages",
        headers=headers,
        json={"content": "Try Goa"},
    )
    assert failed_msg_resp.status_code == 409

    # Also test while RUNNING using a paused runner
    gate = asyncio.Event()

    class BlockingPlanner(Planner):
        async def plan(self, request: PlanRequest, report: ProgressReporter) -> PlanResult:
            await gate.wait()
            return await get_planner(get_settings()).plan(request, report)

    slow_runner = PlanRunner(TestSessionLocal, lambda _s: BlockingPlanner(), get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: slow_runner

    second_resp = await client.post(
        "/api/v1/plan/generate",
        headers=headers,
        json={"prompt": "2 days in Goa"},
    )
    second_id = second_resp.json()["session_id"]
    await asyncio.sleep(0.02)

    running_msg_resp = await client.post(
        f"/api/v1/plan/sessions/{second_id}/messages",
        headers=headers,
        json={"content": "Wait"},
    )
    assert running_msg_resp.status_code == 409
    gate.set()
    await slow_runner.wait_idle()


async def test_owner_isolation_across_endpoints(client, make_token, plan_runner):
    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())
    headers_a = _auth_headers(make_token, user_id=user_a, email="a@travio.app")
    headers_b = _auth_headers(make_token, user_id=user_b, email="b@travio.app")

    gen_resp = await client.post(
        "/api/v1/plan/generate",
        headers=headers_a,
        json={"prompt": "Weekend trip"},
    )
    session_id = gen_resp.json()["session_id"]
    await plan_runner.wait_idle()

    assert (await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers_b)).status_code == 404
    assert (
        await client.post(
            f"/api/v1/plan/sessions/{session_id}/messages",
            headers=headers_b,
            json={"content": "Goa"},
        )
    ).status_code == 404
    assert (await client.delete(f"/api/v1/plan/sessions/{session_id}", headers=headers_b)).status_code == 404

    list_b = await client.get("/api/v1/plan/sessions", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["sessions"] == []


async def test_list_and_delete_sessions(client, make_token, plan_runner):
    headers = _auth_headers(make_token)
    ids = []
    for city in ["Mysuru", "Goa", "Jaipur"]:
        resp = await client.post(
            "/api/v1/plan/generate",
            headers=headers,
            json={"prompt": f"2 days in {city}"},
        )
        ids.append(resp.json()["session_id"])
        await plan_runner.wait_idle()

    list_resp = await client.get("/api/v1/plan/sessions?limit=2&offset=0", headers=headers)
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert len(data["sessions"]) == 2
    assert data["has_more"] is True
    assert data["sessions"][0]["has_plan"] is True

    del_resp = await client.delete(f"/api/v1/plan/sessions/{ids[0]}", headers=headers)
    assert del_resp.status_code == 204
    assert (await client.get(f"/api/v1/plan/sessions/{ids[0]}", headers=headers)).status_code == 404


async def test_active_session_limit_and_rate_limit(client, make_token, db_session, plan_runner, monkeypatch):
    user_id = uuid.uuid4()
    headers = _auth_headers(make_token, user_id=str(user_id), email="limit@travio.app")

    # Seed user and 2 active sessions directly in DB
    db_session.add(Profile(id=user_id, email="limit@travio.app"))
    await db_session.flush()
    db_session.add_all(
        [
            PlanningSession(user_id=user_id, title="One", status="PENDING", progress=0, prompt="2 days in Goa"),
            PlanningSession(user_id=user_id, title="Two", status="RUNNING", progress=10, prompt="2 days in Hampi"),
        ]
    )
    await db_session.commit()

    active_limit_resp = await client.post(
        "/api/v1/plan/generate",
        headers=headers,
        json={"prompt": "2 days in Mysuru"},
    )
    assert active_limit_resp.status_code == 429

    # Now clear active rows and verify per-minute rate limit
    monkeypatch.setenv("PLAN_GENERATE_RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    other_headers = _auth_headers(make_token, email="rate@travio.app")
    for _ in range(2):
        ok = await client.post(
            "/api/v1/plan/generate",
            headers=other_headers,
            json={"prompt": "2 days in Goa"},
        )
        assert ok.status_code == 202
        await plan_runner.wait_idle()

    rate_resp = await client.post(
        "/api/v1/plan/generate",
        headers=other_headers,
        json={"prompt": "2 days in Goa"},
    )
    assert rate_resp.status_code == 429
    assert "Retry-After" in rate_resp.headers


async def test_generate_validation_422(client, make_token, plan_runner):
    headers = _auth_headers(make_token)
    for bad_body in [
        {"prompt": "hi"},
        {"prompt": "    "},
        {"prompt": "3 days in Goa", "extra": True},
    ]:
        resp = await client.post("/api/v1/plan/generate", headers=headers, json=bad_body)
        assert resp.status_code == 422
