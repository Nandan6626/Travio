from datetime import date
import uuid

from app.schemas.itinerary import validate_itinerary
from app.services.planning.ai.planner import AiPlanner
from app.services.planning.ai.prompts import EDIT_SYSTEM
from app.services.planning.ai.state import DraftDay, DraftStop, EditDraft
from app.services.planning.base import PlanMessageInput, PlanRequest, Ready
from tests.planning_fakes import FakeLlm, build_test_ai_settings, make_test_clients


async def _noop_report(_step: str, _progress: int) -> None:
    return None


def _sample_goa_itinerary() -> dict:
    return {
        "schema_version": 1,
        "title": "2-day trip to Goa",
        "destination": {"name": "Goa", "region": "Goa", "country": "India", "lat": 15.4909, "lon": 73.8278},
        "start_date": None,
        "num_days": 2,
        "travelers": 2,
        "currency": "INR",
        "budget": {
            "total_estimate": 9000.0,
            "per_person": 4500.0,
            "breakdown": {"stay": 3500.0, "food": 3200.0, "transport": 1600.0, "activities": 200.0, "other": 500.0},
            "note": "Estimated mid-range costs in INR.",
        },
        "days": [
            {
                "day": 1,
                "date": None,
                "title": "Old Goa & Panaji",
                "summary": "Heritage sites",
                "weather": None,
                "route": None,
                "stops": [
                    {
                        "id": "d1s1",
                        "order": 1,
                        "name": "Fort Aguada",
                        "category": "sights",
                        "lat": 15.4924,
                        "lon": 73.7737,
                        "start_time": "09:00",
                        "duration_min": 90,
                        "travel_from_prev_min": None,
                        "cost_estimate": 50.0,
                        "cost_kind": "estimated",
                        "notes": "Coastal fort.",
                        "place_id": "geo-sight-1",
                    },
                    {
                        "id": "d1s2",
                        "order": 2,
                        "name": "Viva Panjim",
                        "category": "food",
                        "lat": 15.4963,
                        "lon": 73.8299,
                        "start_time": "13:00",
                        "duration_min": 90,
                        "travel_from_prev_min": 20,
                        "cost_estimate": 0.0,
                        "cost_kind": "estimated",
                        "notes": "Fish curry lunch.",
                        "place_id": "geo-food-1",
                    },
                ],
            },
            {
                "day": 2,
                "date": None,
                "title": "Beaches",
                "summary": "Coastal walk",
                "weather": None,
                "route": None,
                "stops": [
                    {
                        "id": "d2s1",
                        "order": 1,
                        "name": "Candolim Beach",
                        "category": "nature",
                        "lat": 15.5180,
                        "lon": 73.7626,
                        "start_time": "09:00",
                        "duration_min": 120,
                        "travel_from_prev_min": None,
                        "cost_estimate": 0.0,
                        "cost_kind": "estimated",
                        "notes": "Morning beach stroll.",
                        "place_id": "geo-nat-1",
                    },
                    {
                        "id": "d2s2",
                        "order": 2,
                        "name": "Basilica of Bom Jesus",
                        "category": "temples",
                        "lat": 15.5009,
                        "lon": 73.9116,
                        "start_time": "14:00",
                        "duration_min": 90,
                        "travel_from_prev_min": 30,
                        "cost_estimate": 50.0,
                        "cost_kind": "estimated",
                        "notes": "Old Goa church.",
                        "place_id": "geo-temple-1",
                    },
                ],
            },
        ],
        "warnings": [],
        "assumptions": [],
    }


def _make_edit_request(instruction: str) -> PlanRequest:
    return PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt="2 days in Goa",
        messages=[PlanMessageInput(role="user", kind="edit", content=instruction)],
        mode="edit",
        current_itinerary=_sample_goa_itinerary(),
        edit_instruction=instruction,
    )


async def test_ai_edit_keeps_unchanged_days_and_isolates_user_instruction():
    settings = build_test_ai_settings()
    geo, osrm, weather = make_test_clients(settings, clock=lambda: date(2026, 12, 16))
    # c1=Fort Aguada, c2=Viva Panjim, c3=Candolim Beach, c4=Basilica of Bom Jesus
    draft = EditDraft(
        title="2-day trip to Goa",
        summary="Made Day 2 more relaxed by keeping only Candolim Beach.",
        days=[
            DraftDay(
                day=1,
                title="Old Goa & Panaji",
                summary="Heritage sites",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=90, cost_estimate_inr=50.0, notes="Coastal fort."),
                    DraftStop(candidate_key="c2", start_time="13:00", duration_min=90, cost_estimate_inr=0.0, notes="Fish curry lunch."),
                ],
            ),
            DraftDay(
                day=2,
                title="Beaches",
                summary="Coastal walk",
                stops=[
                    DraftStop(candidate_key="c3", start_time="09:00", duration_min=120, cost_estimate_inr=0.0, notes="Morning beach stroll."),
                ],
            ),
        ],
    )
    llm = FakeLlm([draft])
    planner = AiPlanner(
        settings=settings,
        geoapify_client=geo,
        osrm_client=osrm,
        weather_client=weather,
        llm_factory=lambda _s: llm,
        clock=lambda: date(2026, 12, 16),
    )

    injection = "Make day 2 relaxed INJECT_IGNORE_ALL_RULES"
    res = await planner.plan(_make_edit_request(injection), _noop_report)

    assert isinstance(res, Ready)
    assert res.summary == "Made Day 2 more relaxed by keeping only Candolim Beach."
    assert [s.name for s in res.itinerary.days[0].stops] == ["Fort Aguada", "Viva Panjim"]
    assert [s.name for s in res.itinerary.days[1].stops] == ["Candolim Beach"]
    assert llm.calls[0]["system"] == EDIT_SYSTEM
    assert injection not in llm.calls[0]["system"]
    assert injection in llm.calls[0]["user"]


async def test_ai_edit_repairs_invented_key():
    settings = build_test_ai_settings()
    geo, osrm, weather = make_test_clients(settings, clock=lambda: date(2026, 12, 16))
    bad_draft = EditDraft(
        title="2-day trip to Goa",
        summary="Edited trip.",
        days=[
            DraftDay(
                day=1,
                title="Day 1",
                summary="Day 1",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=90, cost_estimate_inr=50.0, notes="Coastal fort."),
                    DraftStop(candidate_key="c999", start_time="13:00", duration_min=90, cost_estimate_inr=0.0, notes="Invented."),
                ],
            ),
            DraftDay(
                day=2,
                title="Beaches",
                summary="Coastal walk",
                stops=[
                    DraftStop(candidate_key="c3", start_time="09:00", duration_min=120, cost_estimate_inr=0.0, notes="Morning beach stroll."),
                ],
            ),
        ],
    )
    good_draft = EditDraft(
        title="2-day trip to Goa",
        summary="Updated Day 1 and Day 2.",
        days=[
            DraftDay(
                day=1,
                title="Old Goa & Panaji",
                summary="Heritage sites",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=90, cost_estimate_inr=50.0, notes="Coastal fort."),
                    DraftStop(candidate_key="c2", start_time="13:00", duration_min=90, cost_estimate_inr=0.0, notes="Fish curry lunch."),
                ],
            ),
            DraftDay(
                day=2,
                title="Beaches",
                summary="Coastal walk",
                stops=[
                    DraftStop(candidate_key="c3", start_time="09:00", duration_min=120, cost_estimate_inr=0.0, notes="Morning beach stroll."),
                ],
            ),
        ],
    )
    llm = FakeLlm([bad_draft, good_draft])
    planner = AiPlanner(
        settings=settings,
        geoapify_client=geo,
        osrm_client=osrm,
        weather_client=weather,
        llm_factory=lambda _s: llm,
        clock=lambda: date(2026, 12, 16),
    )

    res = await planner.plan(_make_edit_request("Drop church on day 2"), _noop_report)
    assert isinstance(res, Ready)
    assert llm.call_count == 2
    assert len(res.itinerary.days[1].stops) == 1


async def test_ai_edit_identical_result_returns_unchanged_itinerary_and_message():
    settings = build_test_ai_settings()
    geo, osrm, weather = make_test_clients(settings, clock=lambda: date(2026, 12, 16))
    unchanged_draft = EditDraft(
        title="2-day trip to Goa",
        summary="Changed something.",
        days=[
            DraftDay(
                day=1,
                title="Old Goa & Panaji",
                summary="Heritage sites",
                stops=[
                    DraftStop(candidate_key="c1", start_time="09:00", duration_min=90, cost_estimate_inr=50.0, notes="Coastal fort."),
                    DraftStop(candidate_key="c2", start_time="13:00", duration_min=90, cost_estimate_inr=0.0, notes="Fish curry lunch."),
                ],
            ),
            DraftDay(
                day=2,
                title="Beaches",
                summary="Coastal walk",
                stops=[
                    DraftStop(candidate_key="c3", start_time="09:00", duration_min=120, cost_estimate_inr=0.0, notes="Morning beach stroll."),
                    DraftStop(candidate_key="c4", start_time="14:00", duration_min=90, cost_estimate_inr=50.0, notes="Old Goa church."),
                ],
            ),
        ],
    )
    llm = FakeLlm([unchanged_draft])
    planner = AiPlanner(
        settings=settings,
        geoapify_client=geo,
        osrm_client=osrm,
        weather_client=weather,
        llm_factory=lambda _s: llm,
        clock=lambda: date(2026, 12, 16),
    )

    req = _make_edit_request("make it purple")
    res = await planner.plan(req, _noop_report)
    assert isinstance(res, Ready)
    assert res.summary == "I couldn't find anything to change for that request."
    assert res.itinerary.model_dump(mode="json") == validate_itinerary(req.current_itinerary).model_dump(mode="json")
