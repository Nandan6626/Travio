import uuid

from app.services.planning.base import NeedsInput, PlanMessageInput, PlanRequest, Ready
from app.services.planning.fake import FakePlanner


async def _noop_report(_step: str, _progress: int) -> None:
    return None


async def _make_initial(prompt: str = "2 days in Mysuru for 4 friends"):
    planner = FakePlanner(step_delay_seconds=0)
    req = PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt=prompt,
        messages=[PlanMessageInput(role="user", kind="prompt", content=prompt)],
    )
    res = await planner.plan(req, _noop_report)
    assert isinstance(res, Ready)
    return planner, res.itinerary


def _edit_req(current, instruction: str) -> PlanRequest:
    return PlanRequest(
        session_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        prompt="edit",
        messages=[PlanMessageInput(role="user", kind="edit", content=instruction)],
        mode="edit",
        current_itinerary=current.model_dump(mode="json"),
        edit_instruction=instruction,
    )


async def test_fake_edit_swap_days():
    planner, current = await _make_initial("2 days in Mysuru for 4 friends")
    d1_names = [s.name for s in current.days[0].stops]
    d2_names = [s.name for s in current.days[1].stops]

    res = await planner.plan(_edit_req(current, "Swap day 1 and day 2"), _noop_report)
    assert isinstance(res, Ready)
    assert [s.name for s in res.itinerary.days[0].stops] == d2_names
    assert [s.name for s in res.itinerary.days[1].stops] == d1_names
    assert "Swapped" in (res.summary or "")


async def test_fake_edit_remove_place_renumbers_and_keeps_budget_consistent():
    planner, current = await _make_initial("2 days in Mysuru for 4 friends")
    res = await planner.plan(_edit_req(current, "remove Devaraja Market"), _noop_report)
    assert isinstance(res, Ready)
    day1_stops = res.itinerary.days[0].stops
    assert all("Devaraja Market" not in s.name for s in day1_stops)
    assert [s.order for s in day1_stops] == list(range(1, len(day1_stops) + 1))

    expected_activities = round(
        sum(float(s.cost_estimate or 0.0) for d in res.itinerary.days for s in d.stops)
        * res.itinerary.travelers,
        2,
    )
    assert res.itinerary.budget is not None
    assert res.itinerary.budget.breakdown.activities == expected_activities


async def test_fake_edit_more_relaxed_drops_stop():
    planner, current = await _make_initial("2 days in Mysuru")
    orig_day2_len = len(current.days[1].stops)
    res = await planner.plan(_edit_req(current, "Make day 2 more relaxed"), _noop_report)
    assert isinstance(res, Ready)
    assert len(res.itinerary.days[1].stops) == orig_day2_len - 1
    assert len(res.itinerary.days[0].stops) == len(current.days[0].stops)


async def test_fake_edit_vegetarian_notes():
    planner, current = await _make_initial("2 days in Mysuru")
    res = await planner.plan(_edit_req(current, "Add a vegetarian lunch"), _noop_report)
    assert isinstance(res, Ready)
    food_stops = [s for d in res.itinerary.days for s in d.stops if s.category == "food"]
    assert len(food_stops) >= 1
    assert all(s.notes == "Vegetarian options available." for s in food_stops)


async def test_fake_edit_add_known_place():
    planner, current = await _make_initial("2 days in Mysuru")
    before_count = sum(len(d.stops) for d in current.days)
    res = await planner.plan(_edit_req(current, "add Brindavan Gardens"), _noop_report)
    assert isinstance(res, Ready)
    after_names = [s.name for d in res.itinerary.days for s in d.stops]
    assert "Brindavan Gardens" in after_names
    assert len(after_names) == before_count + 1


async def test_fake_edit_unknown_request_returns_needs_input():
    planner, current = await _make_initial("2 days in Mysuru")
    res = await planner.plan(_edit_req(current, "make it purple"), _noop_report)
    assert isinstance(res, NeedsInput)
    assert "In test mode I can" in res.question
