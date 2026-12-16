from datetime import date
import uuid
import httpx
import pytest

from app.schemas.place import CityOut
from app.services.planning.ai.nodes import (
    PlanningDeps,
    find_places_node,
    resolve_city_node,
    understand_node,
    validate_and_route_node,
)
from app.services.planning.ai.prompts import BUILD_SYSTEM, UNDERSTAND_SYSTEM
from app.services.planning.ai.state import Candidate, DraftDay, DraftItinerary, DraftStop, TripIntent
from app.services.planning.base import PlanMessageInput, PlanRequest, PlannerError
from tests.planning_fakes import (
    FakeLlm,
    build_test_ai_settings,
    make_geoapify_mock_handler,
    make_osrm_mock_handler,
    make_test_clients,
)


def _req(prompt: str = "Plan a trip") -> PlanRequest:
    return PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt=prompt,
        messages=[PlanMessageInput(role="user", kind="prompt", content=prompt)],
    )


async def _noop_report(_step: str, _progress: int) -> None:
    return None


async def test_understand_clamps_days_strips_past_date_and_isolates_prompt():
    settings = build_test_ai_settings(ai_max_days=7)
    fixed_today = date(2026, 12, 16)
    llm = FakeLlm(
        [
            TripIntent(
                destination="Goa",
                num_days=10,
                start_date=date(2026, 12, 1),
                travelers=None,
                budget_level=None,
                interests=[],
                pace=None,
                needs_clarification=False,
            )
        ]
    )
    geo, osrm, weather = make_test_clients(settings, clock=lambda: fixed_today)
    deps = PlanningDeps(
        llm=llm,
        geoapify=geo,
        osrm=osrm,
        weather=weather,
        settings=settings,
        report=_noop_report,
        clock=lambda: fixed_today,
    )

    secret_injection = "INJECTION_STRING_IGNORE_RULES"
    out = await understand_node({"request": _req(secret_injection), "warnings": [], "assumptions": []}, deps)

    assert out["intent"].num_days == 7
    assert out["intent"].start_date is None
    assert out["intent"].travelers == 2
    assert out["intent"].budget_level == "mid"
    assert out["intent"].interests == ["sights", "food"]
    assert any("capped at 7 days" in a for a in out["assumptions"])
    assert any("Past start date removed" in a for a in out["assumptions"])
    assert llm.calls[0]["system"] == UNDERSTAND_SYSTEM
    assert secret_injection not in llm.calls[0]["system"]
    assert secret_injection in llm.calls[0]["user"]


async def test_understand_and_resolve_city_needs_input():
    settings = build_test_ai_settings()
    llm = FakeLlm([TripIntent(destination=None, needs_clarification=True, question="Where to?")])
    geo, osrm, weather = make_test_clients(settings)
    deps = PlanningDeps(
        llm=llm,
        geoapify=geo,
        osrm=osrm,
        weather=weather,
        settings=settings,
        report=_noop_report,
    )

    out1 = await understand_node({"request": _req("Weekend getaway"), "warnings": [], "assumptions": []}, deps)
    assert out1["outcome"] == "needs_input"
    assert out1["question"] == "Where to?"

    out2 = await resolve_city_node(
        {"intent": TripIntent(destination="Atlantis", num_days=2)},
        deps,
    )
    assert out2["outcome"] == "needs_input"
    assert "Atlantis" in out2["question"]


async def test_find_places_dedups_nearby_caps_and_checks_minimum():
    settings = build_test_ai_settings(ai_max_candidates=4)
    places = {
        "catering.": [
            {
                "properties": {
                    "place_id": "p1",
                    "name": "Spice Kitchen",
                    "categories": ["catering.restaurant"],
                    "lat": 15.5000,
                    "lon": 73.8000,
                }
            },
            {
                # Different place_id, same name 10m away -> must deduplicate
                "properties": {
                    "place_id": "p2",
                    "name": "Spice  Kitchen",
                    "categories": ["catering.restaurant"],
                    "lat": 15.50005,
                    "lon": 73.80005,
                }
            },
            {
                "properties": {
                    "place_id": "p3",
                    "name": "Coastal Cafe",
                    "categories": ["catering.cafe"],
                    "lat": 15.5200,
                    "lon": 73.8200,
                }
            },
        ],
        "tourism.": [
            {
                "properties": {
                    "place_id": "p4",
                    "name": "Old Fort",
                    "categories": ["tourism.sights"],
                    "lat": 15.5400,
                    "lon": 73.8400,
                }
            },
            {
                "properties": {
                    "place_id": "p5",
                    "name": "Museum",
                    "categories": ["tourism.sights"],
                    "lat": 15.5500,
                    "lon": 73.8500,
                }
            },
            {
                "properties": {
                    "place_id": "p6",
                    "name": "Light House",
                    "categories": ["tourism.sights"],
                    "lat": 15.5600,
                    "lon": 73.8600,
                }
            },
        ],
    }
    geo, osrm, weather = make_test_clients(
        settings,
        geoapify_handler=make_geoapify_mock_handler(places_by_category=places),
    )
    deps = PlanningDeps(
        llm=FakeLlm([]),
        geoapify=geo,
        osrm=osrm,
        weather=weather,
        settings=settings,
        report=_noop_report,
    )

    res = await find_places_node(
        {
            "intent": TripIntent(destination="Goa", num_days=2, interests=["sights", "food"]),
            "city": CityOut(name="Goa", formatted="Goa, India", lat=15.49, lon=73.82, place_id="city-goa-1"),
        },
        deps,
    )
    names = [c.name for c in res["candidates"].values()]
    assert len(names) == 4
    assert len(set(names)) == 4

    # Not enough places raises PlannerError
    few_geo, osrm2, weather2 = make_test_clients(
        settings,
        geoapify_handler=make_geoapify_mock_handler(places_by_category={"tourism.": [places["tourism."][0]]}),
    )
    few_deps = PlanningDeps(
        llm=FakeLlm([]),
        geoapify=few_geo,
        osrm=osrm2,
        weather=weather2,
        settings=settings,
        report=_noop_report,
    )
    with pytest.raises(PlannerError) as exc_info:
        await find_places_node(
            {
                "intent": TripIntent(destination="Goa", num_days=3, interests=["sights"]),
                "city": CityOut(name="Goa", formatted="Goa, India", lat=15.49, lon=73.82, place_id="city-goa-1"),
            },
            few_deps,
        )
    assert exc_info.value.code == "not_enough_places"


async def test_validate_and_route_triggers_one_repair_and_handles_osrm_failure():
    settings = build_test_ai_settings()
    candidates = {
        "c1": Candidate(key="c1", place_id="p1", name="Fort Aguada", category="sights", lat=15.4924, lon=73.7737),
        "c2": Candidate(key="c2", place_id="p2", name="Viva Panjim", category="food", lat=15.4963, lon=73.8299),
        "c3": Candidate(key="c3", place_id="p3", name="Candolim Beach", category="nature", lat=15.5180, lon=73.7626),
        "c4": Candidate(key="c4", place_id="p4", name="Panjim Inn", category="stays", lat=15.4960, lon=73.8300),
    }
    intent = TripIntent(destination="Goa", num_days=1, travelers=2)

    bad_draft = DraftItinerary(
        title="Goa Trip",
        days=[
            DraftDay(
                day=1,
                title="Day 1",
                summary="Explore",
                stops=[
                    DraftStop(candidate_key="c99", start_time="09:00", duration_min=60, cost_estimate_inr=0, notes=""),
                    DraftStop(candidate_key="c4", start_time="11:00", duration_min=60, cost_estimate_inr=0, notes=""),
                ],
            )
        ],
    )

    geo, osrm_fail, weather = make_test_clients(
        settings,
        osrm_handler=make_osrm_mock_handler(fail=True),
    )
    deps = PlanningDeps(
        llm=FakeLlm([]),
        geoapify=geo,
        osrm=osrm_fail,
        weather=weather,
        settings=settings,
        report=_noop_report,
    )

    # First pass triggers repair
    pass1 = await validate_and_route_node(
        {
            "intent": intent,
            "candidates": candidates,
            "draft": bad_draft,
            "repaired": False,
            "warnings": [],
            "assumptions": [],
        },
        deps,
    )
    assert pass1["repaired"] is True
    assert "c99" in pass1["repair_feedback"]

    # After repair, valid overlapping stops + failed OSRM -> fallback travel times + pushed start time
    good_draft = DraftItinerary(
        title="Goa Trip",
        days=[
            DraftDay(
                day=1,
                title="Day 1",
                summary="Explore",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=120, cost_estimate_inr=50, notes="Fort"),
                    # Overlapping at 10:00 despite 09:00+120min+haversine -> pushed >= 11:05
                    DraftStop(candidate_key="c2", start_time="10:00", duration_min=60, cost_estimate_inr=400, notes="Lunch"),
                    # Duplicate / invented key alongside valid stops should not loop again
                    DraftStop(candidate_key="c99", start_time="15:00", duration_min=60, cost_estimate_inr=0, notes="Fake"),
                ],
            )
        ],
    )

    pass2 = await validate_and_route_node(
        {
            "intent": intent,
            "candidates": candidates,
            "draft": good_draft,
            "repaired": True,
            "warnings": [],
            "assumptions": [],
        },
        deps,
    )
    assert pass2.get("repair_feedback") is None
    stops = pass2["stop_payloads"][1]
    assert [s["place_id"] for s in stops] == ["p1", "p2"]
    assert stops[1]["travel_from_prev_min"] >= 5
    assert stops[1]["start_time"] > "11:00"
    assert any("routing service unavailable" in w for w in pass2["warnings"])
    assert any("skipped" in w for w in pass2["warnings"])
    assert any("Adjusted some start times" in a for a in pass2["assumptions"])
    assert pass2["day_routes"][1] is None


async def test_validate_and_route_saves_osrm_routes_and_skips_one_stop_day():
    settings = build_test_ai_settings()
    candidates = {
        "c1": Candidate(key="c1", place_id="p1", name="Fort Aguada", category="sights", lat=15.4924, lon=73.7737),
        "c2": Candidate(key="c2", place_id="p2", name="Viva Panjim", category="food", lat=15.4963, lon=73.8299),
        "c3": Candidate(key="c3", place_id="p3", name="Candolim Beach", category="nature", lat=15.5180, lon=73.7626),
    }
    intent = TripIntent(destination="Goa", num_days=2, travelers=2)
    draft = DraftItinerary(
        title="2-day Goa Trip",
        days=[
            DraftDay(
                day=1,
                title="Day 1",
                summary="Two stops",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=90, cost_estimate_inr=50, notes=""),
                    DraftStop(candidate_key="c2", start_time="13:00", duration_min=60, cost_estimate_inr=500, notes=""),
                ],
            ),
            DraftDay(
                day=2,
                title="Day 2",
                summary="One stop",
                stops=[
                    DraftStop(candidate_key="c3", start_time="10:00", duration_min=90, cost_estimate_inr=0, notes=""),
                ],
            ),
        ],
    )

    geo, osrm_ok, weather = make_test_clients(
        settings,
        osrm_handler=make_osrm_mock_handler(fail=False),
    )
    deps = PlanningDeps(
        llm=FakeLlm([]),
        geoapify=geo,
        osrm=osrm_ok,
        weather=weather,
        settings=settings,
        report=_noop_report,
    )

    out = await validate_and_route_node(
        {
            "intent": intent,
            "candidates": candidates,
            "draft": draft,
            "repaired": True,
            "warnings": [],
            "assumptions": [],
        },
        deps,
    )
    day1_route = out["day_routes"][1]
    assert day1_route is not None
    assert day1_route.source == "osrm"
    assert len(day1_route.coordinates) >= 2
    assert day1_route.distance_km == 4.2
    assert day1_route.duration_min == 15
    assert out["day_routes"][2] is None
