from datetime import date
import json
import logging
import uuid
import pytest

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.main import app
from app.schemas.itinerary import validate_itinerary
from app.services.llm import LlmError
from app.services.planning.ai.planner import AiPlanner
from app.services.planning.ai.state import DraftDay, DraftItinerary, DraftStop, TripIntent
from app.services.planning.base import PLAN_STEPS, NeedsInput, PlanRequest, PlannerError, Ready
from app.services.planning.runner import PlanRunner
from tests.conftest import TestSessionLocal
from tests.planning_fakes import FakeLlm, build_test_ai_settings, make_test_clients


def _draft_3_days() -> DraftItinerary:
    return DraftItinerary(
        title="3-day Goa getaway",
        days=[
            DraftDay(
                day=1,
                title="Day 1 in Panaji & Sinquerim",
                summary="Forts and Goan seafood.",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=90, cost_estimate_inr=50, notes="Fort view"),
                    DraftStop(candidate_key="c4", start_time="13:00", duration_min=60, cost_estimate_inr=700, notes="Goan lunch"),
                    DraftStop(candidate_key="c8", start_time="16:30", duration_min=90, cost_estimate_inr=0, notes="Beach sunset"),
                ],
            ),
            DraftDay(
                day=2,
                title="Day 2 North Goa Coast",
                summary="Hilltop views and cafes.",
                stops=[
                    DraftStop(candidate_key="c3", start_time="09:30", duration_min=90, cost_estimate_inr=0, notes="Chapora Fort"),
                    DraftStop(candidate_key="c5", start_time="13:00", duration_min=75, cost_estimate_inr=900, notes="Seafood lunch"),
                    DraftStop(candidate_key="c9", start_time="16:30", duration_min=90, cost_estimate_inr=0, notes="Anjuna shoreline"),
                ],
            ),
            DraftDay(
                day=3,
                title="Day 3 Heritage & Cafes",
                summary="Latin Quarter and beach.",
                stops=[
                    DraftStop(candidate_key="c2", start_time="09:30", duration_min=90, cost_estimate_inr=0, notes="Heritage walk"),
                    DraftStop(candidate_key="c6", start_time="13:00", duration_min=60, cost_estimate_inr=500, notes="Local thali"),
                    DraftStop(candidate_key="c10", start_time="16:30", duration_min=90, cost_estimate_inr=0, notes="Coastal stroll"),
                ],
            ),
        ],
        assumptions=["Grouped nearby coastal areas by day."],
    )


async def test_ai_planner_happy_path_and_logging(caplog):
    settings = build_test_ai_settings()
    fixed_today = date(2026, 12, 16)
    geo, osrm, weather = make_test_clients(settings, clock=lambda: fixed_today)

    llm = FakeLlm(
        [
            TripIntent(
                destination="Goa",
                num_days=3,
                start_date=date(2026, 12, 18),
                travelers=2,
                budget_level="mid",
                interests=["sights", "food", "nature"],
                pace="normal",
            ),
            _draft_3_days(),
        ]
    )

    planner = AiPlanner(
        settings=settings,
        geoapify_client=geo,
        osrm_client=osrm,
        weather_client=weather,
        llm_factory=lambda _s: llm,
        clock=lambda: fixed_today,
    )

    reported: list[tuple[str, int]] = []

    async def report(step: str, progress: int) -> None:
        reported.append((step, progress))

    secret_prompt = "3 days in Goa for 2 friends, love beaches and seafood SECRET_MARKER_99"
    caplog.set_level(logging.INFO, logger="app.services.planning.ai.planner")

    result = await planner.plan(
        PlanRequest(session_id=uuid.uuid4(), user_id=uuid.uuid4(), prompt=secret_prompt),
        report,
    )

    assert isinstance(result, Ready)
    validated = validate_itinerary(result.itinerary)
    assert validated.num_days == 3
    assert validated.travelers == 2
    assert validated.destination.name == "Goa"
    assert reported == PLAN_STEPS
    assert llm.call_count == 2
    assert "SECRET_MARKER_99" not in caplog.text
    assert "llm_calls=2" in caplog.text

    # Every stop place_id comes from fake Geoapify data (prefixed geo-), OSRM route present, size < 60 KB
    assert validated.budget is not None
    per_person_sum = sum(
        stop.cost_estimate or 0.0
        for day in validated.days
        for stop in day.stops
    )
    assert validated.budget.breakdown.activities == round(per_person_sum * validated.travelers, 2)
    assert len(json.dumps(validated.model_dump(mode="json"))) < 60000

    for day in validated.days:
        assert day.weather is not None
        assert day.weather.source == "open-meteo"
        assert day.route is not None
        assert day.route.source == "osrm"
        assert len(day.route.coordinates) >= 2
        for stop in day.stops:
            assert stop.place_id is not None and stop.place_id.startswith("geo-")


async def test_ai_planner_needs_input_and_llm_auth_error():
    settings = build_test_ai_settings()
    geo, osrm, weather = make_test_clients(settings)

    async def report(_s: str, _p: int) -> None:
        return None

    planner_ask = AiPlanner(
        settings=settings,
        geoapify_client=geo,
        osrm_client=osrm,
        weather_client=weather,
        llm_factory=lambda _s: FakeLlm([TripIntent(destination=None, needs_clarification=True, question="Which city?")]),
    )
    res = await planner_ask.plan(
        PlanRequest(session_id=uuid.uuid4(), user_id=uuid.uuid4(), prompt="Plan a trip"),
        report,
    )
    assert isinstance(res, NeedsInput)
    assert res.question == "Which city?"

    planner_auth_err = AiPlanner(
        settings=settings,
        geoapify_client=geo,
        osrm_client=osrm,
        weather_client=weather,
        llm_factory=lambda _s: FakeLlm([LlmError("auth", "Bad API key")]),
    )
    with pytest.raises(PlannerError) as exc_info:
        await planner_auth_err.plan(
            PlanRequest(session_id=uuid.uuid4(), user_id=uuid.uuid4(), prompt="2 days in Goa"),
            report,
        )
    assert exc_info.value.code == "ai_unavailable"


async def test_ai_planner_requires_keys_503_and_works_with_runner_api(client, make_token, monkeypatch):
    monkeypatch.setenv("PLANNER_BACKEND", "ai")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("GEOAPIFY_API_KEY", "")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    headers = {"Authorization": f"Bearer {make_token()}"}
    resp_503 = await client.post(
        "/api/v1/plan/generate",
        headers=headers,
        json={"prompt": "3 days in Goa"},
    )
    assert resp_503.status_code == 503
    assert resp_503.json() == {"detail": "The AI planner is not set up"}

    # Now configure keys and inject fake-backed AiPlanner via PlanRunner
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy")
    monkeypatch.setenv("GEOAPIFY_API_KEY", "geo-test-dummy")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    ai_settings = build_test_ai_settings()
    fixed_today = date(2026, 12, 16)
    geo, osrm, weather = make_test_clients(ai_settings, clock=lambda: fixed_today)

    def planner_factory(_s):
        return AiPlanner(
            settings=ai_settings,
            geoapify_client=geo,
            osrm_client=osrm,
            weather_client=weather,
            llm_factory=lambda _cfg: FakeLlm(
                [
                    TripIntent(
                        destination="Goa",
                        num_days=3,
                        start_date=None,
                        travelers=2,
                        budget_level="mid",
                        interests=["sights", "food", "nature"],
                        pace="normal",
                    ),
                    _draft_3_days(),
                ]
            ),
            clock=lambda: fixed_today,
        )

    runner = PlanRunner(TestSessionLocal, planner_factory, ai_settings)
    app.dependency_overrides[get_plan_runner] = lambda: runner
    try:
        gen = await client.post(
            "/api/v1/plan/generate",
            headers=headers,
            json={"prompt": "3 days in Goa for 2 friends"},
        )
        assert gen.status_code == 202
        session_id = gen.json()["session_id"]

        await runner.wait_idle()
        detail = await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)
        assert detail.status_code == 200
        payload = detail.json()
        assert payload["status"] == "READY"
        validate_itinerary(payload["snapshot"])
    finally:
        app.dependency_overrides.pop(get_plan_runner, None)
        _plan_generate_limiter._buckets.clear()
