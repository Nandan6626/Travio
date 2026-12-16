import uuid

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.main import app
from app.services.planning.factory import get_planner
from app.services.planning.runner import PlanRunner
from tests.conftest import TestSessionLocal


def _assert_utc_tz(value: str) -> None:
    assert isinstance(value, str)
    assert value.endswith("Z") or value.endswith("+00:00"), f"Expected timezone on {value!r}"


async def test_all_api_datetimes_include_utc_timezone(client, make_token, monkeypatch):
    monkeypatch.setenv("FAKE_PLANNER_STEP_DELAY_SECONDS", "0")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()
    runner = PlanRunner(TestSessionLocal, get_planner, get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: runner

    try:
        headers = {
            "Authorization": f"Bearer {make_token(sub=str(uuid.uuid4()), email='tz@travio.app')}"
        }

        me_resp = await client.get("/api/v1/me", headers=headers)
        assert me_resp.status_code == 200
        _assert_utc_tz(me_resp.json()["created_at"])
        _assert_utc_tz(me_resp.json()["updated_at"])

        gen_resp = await client.post(
            "/api/v1/plan/generate",
            headers=headers,
            json={"prompt": "2 days in Mysuru"},
        )
        assert gen_resp.status_code == 202
        session_id = gen_resp.json()["session_id"]
        await runner.wait_idle()

        sess_resp = await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)
        assert sess_resp.status_code == 200
        sess_body = sess_resp.json()
        _assert_utc_tz(sess_body["created_at"])
        _assert_utc_tz(sess_body["updated_at"])
        for msg in sess_body["messages"]:
            _assert_utc_tz(msg["created_at"])

        list_sess_resp = await client.get("/api/v1/plan/sessions", headers=headers)
        assert list_sess_resp.status_code == 200
        _assert_utc_tz(list_sess_resp.json()["sessions"][0]["created_at"])
        _assert_utc_tz(list_sess_resp.json()["sessions"][0]["updated_at"])

        versions_resp = await client.get(
            f"/api/v1/plan/sessions/{session_id}/versions",
            headers=headers,
        )
        assert versions_resp.status_code == 200
        for ver in versions_resp.json():
            _assert_utc_tz(ver["created_at"])

        apply_resp = await client.post(
            f"/api/v1/plan/sessions/{session_id}/apply",
            headers=headers,
            json={"target": "new", "new_trip": {"title": "TZ Trip"}},
        )
        assert apply_resp.status_code == 200
        trip_id = apply_resp.json()["trip_id"]

        sess_after = (await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)).json()
        _assert_utc_tz(sess_after["applied_at"])

        trips_resp = await client.get("/api/v1/trips?when=all", headers=headers)
        assert trips_resp.status_code == 200
        _assert_utc_tz(trips_resp.json()["items"][0]["updated_at"])

        trip_detail_resp = await client.get(f"/api/v1/trips/{trip_id}", headers=headers)
        assert trip_detail_resp.status_code == 200
        _assert_utc_tz(trip_detail_resp.json()["created_at"])
        _assert_utc_tz(trip_detail_resp.json()["updated_at"])
    finally:
        _plan_generate_limiter._buckets.clear()
        app.dependency_overrides.pop(get_plan_runner, None)
