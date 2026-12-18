import asyncio
from datetime import date
import uuid
import pytest

from app.api.deps import _plan_generate_limiter, get_plan_runner
from app.core.config import get_settings
from app.main import app
from app.schemas.itinerary import Weather
from app.services.planning.ai.edit import build_edit_node, load_current_node
from app.services.planning.ai.nodes import (
    PlanningDeps,
    build_days_node,
    find_places_node,
    validate_and_route_node,
)
from app.services.planning.ai.prompts import BUILD_SYSTEM, EDIT_SYSTEM
from app.services.planning.ai.state import DraftDay, DraftItinerary, DraftStop, EditDraft, TripIntent
from app.services.planning.base import PlanMessageInput, PlanRequest
from app.services.planning.factory import get_planner
from app.services.planning.fake import FakePlanner
from app.services.planning.runner import PlanRunner
from app.services.saved_places import wants_saved_places
from tests.conftest import TestSessionLocal
from tests.planning_fakes import (
    FakeLlm,
    build_test_ai_settings,
    make_geoapify_mock_handler,
    make_osrm_mock_handler,
    make_test_clients,
)


@pytest.fixture
def fake_plan_runner(monkeypatch):
    monkeypatch.setenv("PLANNER_BACKEND", "fake")
    monkeypatch.setenv("FAKE_PLANNER_STEP_DELAY_SECONDS", "0")
    get_settings.cache_clear()
    _plan_generate_limiter._buckets.clear()

    runner = PlanRunner(TestSessionLocal, get_planner, get_settings())
    app.dependency_overrides[get_plan_runner] = lambda: runner
    yield runner
    _plan_generate_limiter._buckets.clear()
    app.dependency_overrides.pop(get_plan_runner, None)


def _auth_headers(
    make_token,
    user_id: str | None = None,
    email: str = "traveler@travio.app",
) -> dict[str, str]:
    sub = user_id or str(uuid.uuid4())
    return {"Authorization": f"Bearer {make_token(sub=sub, email=email)}"}


async def _wait_for_session(client, headers, session_id: str, timeout: float = 4.0) -> dict:
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        resp = await client.get(f"/api/v1/plan/sessions/{session_id}", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in {"READY", "NEEDS_INPUT", "FAILED"}:
            return data
        await asyncio.sleep(0.02)
    raise AssertionError("Plan session did not finish in time")


async def test_generate_with_use_saved_places_and_city_filtering(client, make_token, fake_plan_runner):
    h_user = _auth_headers(make_token, user_id=str(uuid.uuid4()), email="user@travio.app")
    h_other = _auth_headers(make_token, user_id=str(uuid.uuid4()), email="other@travio.app")

    # Save 2 Goa places + 1 Mysuru place for caller, and 1 Goa place for other user
    await client.post(
        "/api/v1/me/saved-places",
        headers=h_user,
        json={
            "place_id": "saved-goa-1",
            "name": "Gunpowder Cafe",
            "category": "food",
            "lat": 15.595,
            "lon": 73.765,
            "city": "Goa",
            "note": "Try the appam",
        },
    )
    await client.post(
        "/api/v1/me/saved-places",
        headers=h_user,
        json={
            "place_id": "saved-goa-2",
            "name": "Reis Magos Fort",
            "category": "sights",
            "lat": 15.499,
            "lon": 73.809,
            "city": "Goa",
        },
    )
    await client.post(
        "/api/v1/me/saved-places",
        headers=h_user,
        json={
            "place_id": "saved-mysuru-only",
            "name": "Philomena Church",
            "category": "sights",
            "lat": 12.321,
            "lon": 76.658,
            "city": "Mysuru",
        },
    )
    await client.post(
        "/api/v1/me/saved-places",
        headers=h_other,
        json={
            "place_id": "other-user-place",
            "name": "Secret Other Cove",
            "category": "nature",
            "lat": 15.50,
            "lon": 73.80,
            "city": "Goa",
        },
    )

    gen = await client.post(
        "/api/v1/plan/generate",
        headers=h_user,
        json={"prompt": "2 days in Goa", "use_saved_places": True},
    )
    assert gen.status_code == 202
    session = await _wait_for_session(client, h_user, gen.json()["session_id"])
    assert session["status"] == "READY"
    snapshot = session["snapshot"]
    all_stops = [stop for day in snapshot["days"] for stop in day["stops"]]
    names = [stop["name"] for stop in all_stops]

    assert "Gunpowder Cafe" in names
    assert "Reis Magos Fort" in names
    assert "Philomena Church" not in names
    assert "Secret Other Cove" not in names

    saved_stops = [stop for stop in all_stops if stop["name"] in {"Gunpowder Cafe", "Reis Magos Fort"}]
    assert all(stop["why"] == "You saved this place" for stop in saved_stops)

    gunpowder = next(s for s in all_stops if s["name"] == "Gunpowder Cafe")
    hour, minute = [int(part) for part in gunpowder["start_time"].split(":")]
    mins = hour * 60 + minute
    in_meal_window = (480 <= mins <= 570) or (750 <= mins <= 840) or (1170 <= mins <= 1260)
    assert in_meal_window


async def test_prompt_phrase_triggers_saved_places_and_empty_city_adds_assumption(
    client, make_token, fake_plan_runner
):
    h_user = _auth_headers(make_token, user_id=str(uuid.uuid4()))

    # User only has a saved place in Mysuru, not Hampi
    await client.post(
        "/api/v1/me/saved-places",
        headers=h_user,
        json={
            "place_id": "mys-1",
            "name": "St Philomena Cathedral",
            "category": "sights",
            "lat": 12.321,
            "lon": 76.658,
            "city": "Mysuru",
        },
    )

    gen = await client.post(
        "/api/v1/plan/generate",
        headers=h_user,
        json={"prompt": "2 days in Hampi, include my saved places"},
    )
    assert gen.status_code == 202
    session = await _wait_for_session(client, h_user, gen.json()["session_id"])
    assert session["status"] == "READY"
    assert "You have no saved places in Hampi yet." in session["snapshot"]["assumptions"]


async def test_fake_planner_respects_relaxed_pace_with_many_saved_places():
    planner = FakePlanner(step_delay_seconds=0)
    saved = [
        {
            "place_key": f"geo:g{i}",
            "place_id": f"g{i}",
            "name": f"Saved Spot {i}",
            "category": "sights",
            "lat": 15.50 + i * 0.002,
            "lon": 73.76 + i * 0.002,
            "city": "Goa",
        }
        for i in range(8)
    ]
    req = PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt="2 days in Goa, include my saved places",
        messages=[],
        travel_profile={"pace": "relaxed", "interests": ["culture"], "budget_level": "mid"},
        saved_places=saved,
    )

    async def noop(_s, _p):
        return None

    res = await planner.plan(req, noop)
    # Relaxed 2-day pace allows 2 stops per day (4 stops total)
    assert all(len(day.stops) == 2 for day in res.itinerary.days)


async def test_ai_planner_uses_saved_candidates_in_user_message_only_and_warns_when_ignored():
    settings = build_test_ai_settings()
    geo, osrm, weather = make_test_clients(
        settings,
        geoapify_handler=make_geoapify_mock_handler(),
        osrm_handler=make_osrm_mock_handler(),
        clock=lambda: date(2026, 12, 16),
    )

    saved = [
        {
            "place_key": f"pt:15.{50 + i}000,73.76000:saved spot {i}",
            "place_id": None if i == 0 else f"saved-id-{i}",
            "name": f"Goa Saved Spot {i}",
            "category": "sights",
            "lat": 15.50 + i * 0.01,
            "lon": 73.76 + i * 0.01,
            "city": "Goa",
        }
        for i in range(4)
    ]
    saved.append(
        {
            "place_key": "geo:far-mysuru",
            "place_id": "far-mysuru",
            "name": "Far Mysuru Place",
            "category": "sights",
            "lat": 12.30,
            "lon": 76.65,
            "city": "Mysuru",
        }
    )

    llm = FakeLlm([])
    deps = PlanningDeps(
        llm=llm,
        geoapify=geo,
        osrm=osrm,
        weather=weather,
        settings=settings,
        report=lambda _s, _p: asyncio.sleep(0),
        clock=lambda: date(2026, 12, 16),
    )
    city = await geo.geocode_city("Goa")
    req = PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt="2 days in Goa, include my saved places",
        messages=[PlanMessageInput(role="user", kind="prompt", content="2 days in Goa")],
        saved_places=saved,
    )
    intent = TripIntent(
        destination="Goa",
        num_days=2,
        start_date=None,
        travelers=2,
        budget_level="mid",
        interests=["sights"],
        pace="normal",
    )

    found = await find_places_node(
        {"request": req, "intent": intent, "city": city, "assumptions": []},
        deps,
    )
    candidates = found["candidates"]
    saved_cands = [c for c in candidates.values() if c.saved]
    assert len(saved_cands) == 4
    assert all(c.name != "Far Mysuru Place" for c in saved_cands)

    # LLM uses 0 saved candidates and 2 regular candidates per day (< max 4 per day => room!)
    non_saved_keys = [c.key for c in candidates.values() if not c.saved and c.category != "stays"]
    draft_resp = DraftItinerary(
        title="2-day trip to Goa",
        days=[
            DraftDay(
                day=1,
                title="Day 1",
                summary="Explore",
                stops=[
                    DraftStop(candidate_key=non_saved_keys[0], start_time="09:00", duration_min=90, cost_estimate_inr=200, notes="Sight"),
                    DraftStop(candidate_key=non_saved_keys[1], start_time="11:30", duration_min=90, cost_estimate_inr=200, notes="Sight"),
                ],
            ),
            DraftDay(
                day=2,
                title="Day 2",
                summary="Explore",
                stops=[
                    DraftStop(candidate_key=non_saved_keys[2], start_time="09:00", duration_min=90, cost_estimate_inr=200, notes="Sight"),
                    DraftStop(candidate_key=non_saved_keys[3], start_time="11:30", duration_min=90, cost_estimate_inr=200, notes="Sight"),
                ],
            ),
        ],
        assumptions=[],
    )
    llm_build = FakeLlm([draft_resp])
    deps.llm = llm_build
    state = {
        "request": req,
        "intent": intent,
        "city": city,
        "candidates": candidates,
        "weather": [Weather(summary="Sunny", temp_min_c=25, temp_max_c=31, rain_chance_pct=10, source="open-meteo")],
        "assumptions": list(found["assumptions"]),
        "warnings": [],
    }
    built = await build_days_node(state, deps)
    user_prompt = llm_build.calls[0]["user"]
    assert "Places the traveller saved (prefer these when they fit):" in user_prompt
    assert "Goa Saved Spot 0" in user_prompt
    assert "Places the traveller saved" not in BUILD_SYSTEM

    validated = await validate_and_route_node({**state, **built}, deps)
    assert "Some of your saved places didn't fit this plan." in validated["warnings"]

    # When saved candidate IS picked without why, fallback why and place_id sanitization apply
    first_saved = saved_cands[0]
    draft_with_saved = DraftItinerary(
        title="2-day trip to Goa",
        days=[
            DraftDay(
                day=1,
                title="Day 1",
                summary="Explore",
                stops=[
                    DraftStop(candidate_key=first_saved.key, start_time="09:00", duration_min=90, cost_estimate_inr=200, notes="Saved"),
                    DraftStop(candidate_key=non_saved_keys[0], start_time="11:30", duration_min=90, cost_estimate_inr=200, notes="Sight"),
                ],
            ),
            DraftDay(
                day=2,
                title="Day 2",
                summary="Explore",
                stops=[
                    DraftStop(candidate_key=saved_cands[1].key, start_time="09:00", duration_min=90, cost_estimate_inr=200, notes="Saved"),
                    DraftStop(candidate_key=non_saved_keys[1], start_time="11:30", duration_min=90, cost_estimate_inr=200, notes="Sight"),
                ],
            ),
        ],
        assumptions=[],
    )
    deps.llm = FakeLlm([draft_with_saved])
    built2 = await build_days_node(state, deps)
    validated2 = await validate_and_route_node({**state, **built2}, deps)
    day1_stop0 = validated2["stop_payloads"][1][0]
    assert day1_stop0["why"] == "You saved this place"
    assert day1_stop0["place_id"] is None  # first_saved had no Geoapify place_id

    # Edit mode also passes saved candidates in USER message only
    edit_req = PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt="2 days in Goa",
        messages=[PlanMessageInput(role="user", kind="edit", content="add my saved places")],
        mode="edit",
        current_itinerary={
            "schema_version": 1,
            "title": "2-day trip to Goa",
            "destination": {"name": "Goa", "lat": 15.5, "lon": 73.8},
            "num_days": 1,
            "travelers": 2,
            "currency": "INR",
            "budget": {
                "total_estimate": 5000,
                "per_person": 2500,
                "breakdown": {"stay": 3000, "food": 1000, "transport": 500, "activities": 500, "other": 0},
            },
            "days": [
                {
                    "day": 1,
                    "title": "Day 1",
                    "summary": "Beach",
                    "stops": [
                        {
                            "id": "d1s1",
                            "order": 1,
                            "name": "Baga Beach",
                            "category": "nature",
                            "lat": 15.55,
                            "lon": 73.75,
                            "start_time": "09:00",
                            "duration_min": 90,
                        }
                    ],
                }
            ],
            "warnings": [],
            "assumptions": [],
        },
        edit_instruction="add my saved places",
        saved_places=saved,
    )
    loaded = await load_current_node({"request": edit_req}, deps)
    found_edit = await find_places_node({**loaded, "request": edit_req, "city": city}, deps)
    deps.llm = FakeLlm(
        [
            EditDraft(
                title="2-day trip to Goa",
                days=loaded["current_draft"].days,
                summary="Checked saved places",
            )
        ]
    )
    await build_edit_node(
        {**loaded, **found_edit, "request": edit_req, "city": city},
        deps,
    )
    assert "Places the traveller saved (prefer these when they fit):" in deps.llm.calls[0]["user"]
    assert "Places the traveller saved" not in EDIT_SYSTEM


@pytest.mark.parametrize(
    "text,expected",
    [
        ("include my saved places", True),
        ("use my favourites", True),
        ("places I saved", True),
        ("(Use my saved places.)", True),
        ("3 days in Goa", False),
        ("I saved money for this trip", False),
        ("my list of temples", False),
    ],
)
def test_wants_saved_places_phrase_detection(text, expected):
    assert wants_saved_places(text) is expected


async def test_ai_planner_system_prompts_byte_identical_with_and_without_saved_places():
    settings = build_test_ai_settings()
    geo, osrm, weather = make_test_clients(
        settings,
        geoapify_handler=make_geoapify_mock_handler(),
        osrm_handler=make_osrm_mock_handler(),
        clock=lambda: date(2026, 12, 16),
    )
    city = await geo.geocode_city("Goa")
    saved = [
        {
            "place_key": "geo:s1",
            "place_id": "s1",
            "name": "Gunpowder Cafe",
            "category": "food",
            "lat": 15.595,
            "lon": 73.765,
            "city": "Goa",
        }
    ]
    intent = TripIntent(
        destination="Goa",
        num_days=2,
        start_date=None,
        travelers=2,
        budget_level="mid",
        interests=["sights"],
        pace="normal",
    )

    async def _run_build(saved_list):
        deps = PlanningDeps(
            llm=FakeLlm([]),
            geoapify=geo,
            osrm=osrm,
            weather=weather,
            settings=settings,
            report=lambda _s, _p: asyncio.sleep(0),
            clock=lambda: date(2026, 12, 16),
        )
        req = PlanRequest(
            session_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            prompt="2 days in Goa",
            messages=[PlanMessageInput(role="user", kind="prompt", content="2 days in Goa")],
            saved_places=saved_list,
        )
        found = await find_places_node(
            {"request": req, "intent": intent, "city": city, "assumptions": []},
            deps,
        )
        cands = found["candidates"]
        keys = [c.key for c in cands.values() if c.category != "stays"]
        llm = FakeLlm(
            [
                DraftItinerary(
                    title="2-day trip to Goa",
                    days=[
                        DraftDay(
                            day=1,
                            title="Day 1",
                            summary="Explore",
                            stops=[
                                DraftStop(candidate_key=keys[0], start_time="09:00", duration_min=90, cost_estimate_inr=200, notes="Stop"),
                                DraftStop(candidate_key=keys[1], start_time="11:30", duration_min=90, cost_estimate_inr=200, notes="Stop"),
                            ],
                        ),
                        DraftDay(
                            day=2,
                            title="Day 2",
                            summary="Explore",
                            stops=[
                                DraftStop(candidate_key=keys[2], start_time="09:00", duration_min=90, cost_estimate_inr=200, notes="Stop"),
                                DraftStop(candidate_key=keys[3], start_time="11:30", duration_min=90, cost_estimate_inr=200, notes="Stop"),
                            ],
                        ),
                    ],
                    assumptions=[],
                )
            ]
        )
        deps.llm = llm
        await build_days_node(
            {
                "request": req,
                "intent": intent,
                "city": city,
                "candidates": cands,
                "weather": None,
                "assumptions": list(found["assumptions"]),
                "warnings": [],
            },
            deps,
        )
        return llm.calls[0]

    without_saved = await _run_build(None)
    with_saved = await _run_build(saved)
    assert with_saved["system"] == without_saved["system"]
    assert "Gunpowder Cafe" in with_saved["user"]
    assert "Gunpowder Cafe" not in without_saved["user"]


async def test_w14_edit_add_my_saved_places_on_ready_plan(client, make_token, fake_plan_runner):
    headers = _auth_headers(make_token, user_id=str(uuid.uuid4()), email="edit-saved@travio.app")

    # Initial 2-day Goa plan without saved places
    gen = await client.post(
        "/api/v1/plan/generate",
        headers=headers,
        json={"prompt": "2 days in Goa"},
    )
    assert gen.status_code == 202
    sid = gen.json()["session_id"]
    initial = await _wait_for_session(client, headers, sid)
    assert initial["status"] == "READY"
    initial_names = {s["name"] for d in initial["snapshot"]["days"] for s in d["stops"]}

    # User saves a new Goa spot after initial generation
    save_resp = await client.post(
        "/api/v1/me/saved-places",
        headers=headers,
        json={
            "place_id": "goa-edit-saved-1",
            "name": "Cabo de Rama",
            "category": "sights",
            "lat": 15.089,
            "lon": 73.921,
            "city": "Goa",
        },
    )
    assert save_resp.status_code == 201
    assert "Cabo de Rama" not in initial_names

    # Edit via W14 chat endpoint
    edit_resp = await client.post(
        f"/api/v1/plan/sessions/{sid}/messages",
        headers=headers,
        json={"content": "add my saved places"},
    )
    assert edit_resp.status_code == 202
    edited = await _wait_for_session(client, headers, sid)
    assert edited["status"] == "READY"
    stops = [s for d in edited["snapshot"]["days"] for s in d["stops"]]
    cabo = next((s for s in stops if s["name"] == "Cabo de Rama"), None)
    assert cabo is not None
    assert cabo["why"] == "You saved this place"
