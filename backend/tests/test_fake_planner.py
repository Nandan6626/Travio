import uuid
import pytest

from app.schemas.itinerary import validate_itinerary
from app.services.planning.base import (
    PLAN_STEPS,
    NeedsInput,
    PlanMessageInput,
    PlanRequest,
    PlannerError,
    Ready,
)
from app.services.planning.fake import FakePlanner


def _make_request(prompt: str, messages: list[PlanMessageInput] | None = None) -> PlanRequest:
    return PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt=prompt,
        messages=messages or [],
    )


async def test_fake_planner_returns_ready_for_known_city():
    planner = FakePlanner(step_delay_seconds=0)
    reported: list[tuple[str, int]] = []

    async def report(step: str, progress: int) -> None:
        reported.append((step, progress))

    result = await planner.plan(_make_request("3 days in Goa"), report)

    assert isinstance(result, Ready)
    assert result.itinerary.num_days == 3
    assert result.itinerary.destination.name == "Goa"
    assert reported == PLAN_STEPS
    validated = validate_itinerary(result.itinerary)
    stop_names = [stop.name for day in validated.days for stop in day.stops]
    assert len(stop_names) == len(set(stop_names))


async def test_fake_planner_5_days_has_no_duplicate_places():
    planner = FakePlanner(step_delay_seconds=0)

    async def report(_step: str, _progress: int) -> None:
        return None

    result = await planner.plan(_make_request("5 days in Mysuru for 4 travelers"), report)
    assert isinstance(result, Ready)
    assert result.itinerary.num_days == 5
    assert result.itinerary.travelers == 4
    stop_names = [stop.name for day in result.itinerary.days for stop in day.stops]
    assert len(stop_names) == 15
    assert len(set(stop_names)) == 15


async def test_fake_planner_asks_question_then_resolves_with_answer():
    planner = FakePlanner(step_delay_seconds=0)

    async def report(_step: str, _progress: int) -> None:
        return None

    first = await planner.plan(_make_request("Plan a relaxing weekend trip"), report)
    assert isinstance(first, NeedsInput)
    assert "city" in first.question.lower()

    second = await planner.plan(
        _make_request(
            "Plan a relaxing weekend trip",
            messages=[
                PlanMessageInput(role="user", kind="prompt", content="Plan a relaxing weekend trip"),
                PlanMessageInput(role="assistant", kind="question", content=first.question),
                PlanMessageInput(role="user", kind="answer", content="Jaipur"),
            ],
        ),
        report,
    )
    assert isinstance(second, Ready)
    assert second.itinerary.destination.name == "Jaipur"
    assert second.itinerary.num_days == 2


async def test_fake_planner_raises_error_when_answered_city_still_unknown():
    planner = FakePlanner(step_delay_seconds=0)

    async def report(_step: str, _progress: int) -> None:
        return None

    with pytest.raises(PlannerError) as exc_info:
        await planner.plan(
            _make_request(
                "Plan a trip",
                messages=[
                    PlanMessageInput(role="user", kind="prompt", content="Plan a trip"),
                    PlanMessageInput(role="assistant", kind="question", content="Which city?"),
                    PlanMessageInput(role="user", kind="answer", content="Atlantis"),
                ],
            ),
            report,
        )

    assert exc_info.value.code == "destination_unknown"
    assert "Mysuru" in exc_info.value.friendly_message


async def test_fake_food_stops_fall_inside_meal_windows():
    planner = FakePlanner(step_delay_seconds=0)

    async def report(_step: str, _progress: int) -> None:
        return None

    def _in_meal_window(start_time: str) -> bool:
        return (
            ("08:00" <= start_time <= "09:30")
            or ("12:30" <= start_time <= "14:00")
            or ("19:30" <= start_time <= "21:00")
        )

    for city in ("Mysuru", "Goa", "Jaipur", "Munnar", "Varanasi", "Hampi"):
        result = await planner.plan(_make_request(f"2 days in {city}"), report)
        assert isinstance(result, Ready)
        for day in result.itinerary.days:
            times = [stop.start_time for stop in day.stops if stop.start_time]
            assert times == sorted(times)
            for stop in day.stops:
                if stop.category == "food":
                    assert stop.start_time is not None
                    assert _in_meal_window(stop.start_time), (
                        f"{city} day {day.day} food stop {stop.name} at {stop.start_time}"
                    )


async def test_fake_planner_per_person_costs_and_activities_total():
    from app.services.planning.fake import _CITIES

    planner = FakePlanner(step_delay_seconds=0)

    async def report(_step: str, _progress: int) -> None:
        return None

    result = await planner.plan(_make_request("3 days in Goa for 4 friends"), report)
    assert isinstance(result, Ready)
    itinerary = result.itinerary
    assert itinerary.travelers == 4

    sample_by_name = {p.name: p.cost for p in _CITIES["goa"].places}
    all_stops = [stop for day in itinerary.days for stop in day.stops]
    for stop in all_stops:
        assert stop.cost_estimate == float(sample_by_name[stop.name])

    assert itinerary.budget is not None
    expected_activities = round(sum(s.cost_estimate or 0.0 for s in all_stops) * 4, 2)
    assert itinerary.budget.breakdown.activities == expected_activities


async def test_fake_planner_saves_estimate_routes():
    planner = FakePlanner(step_delay_seconds=0)

    async def report(_step: str, _progress: int) -> None:
        return None

    result = await planner.plan(_make_request("3 days in Goa"), report)
    assert isinstance(result, Ready)
    for day in result.itinerary.days:
        assert day.route is not None
        assert day.route.source == "estimate"
        assert day.route.distance_km is not None and day.route.distance_km >= 0
        assert day.route.duration_min is not None and day.route.duration_min > 0
        assert day.route.coordinates[0] == [round(day.stops[0].lon, 5), round(day.stops[0].lat, 5)]
        assert day.route.coordinates[-1] == [round(day.stops[-1].lon, 5), round(day.stops[-1].lat, 5)]
