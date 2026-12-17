import uuid

from app.services.planning.base import PlanRequest, Ready
from app.services.planning.fake import FakePlanner


async def _noop_report(_step: str, _pct: int) -> None:
    return None


async def test_relaxed_foodie_vs_packed_sightseer_goa_plans_differ_clearly():
    planner = FakePlanner(step_delay_seconds=0.0)

    profile_a = {
        "pace": "relaxed",
        "interests": ["food"],
        "budget_level": "budget",
        "food_pref": "vegetarian",
        "travel_with": "partner",
        "avoid": ["early_mornings"],
    }
    profile_b = {
        "pace": "packed",
        "interests": ["sights", "culture"],
        "budget_level": "premium",
        "food_pref": "any",
        "travel_with": "friends",
        "avoid": [],
    }

    res_a = await planner.plan(
        PlanRequest(
            session_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            prompt="3 days in Goa",
            travel_profile=profile_a,
        ),
        _noop_report,
    )
    res_b = await planner.plan(
        PlanRequest(
            session_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            prompt="3 days in Goa",
            travel_profile=profile_b,
        ),
        _noop_report,
    )

    assert isinstance(res_a, Ready)
    assert isinstance(res_b, Ready)

    plan_a = res_a.itinerary
    plan_b = res_b.itinerary

    # Stops per day match pace ranges
    assert all(2 <= len(d.stops) <= 3 for d in plan_a.days)
    assert all(5 <= len(d.stops) <= 6 for d in plan_b.days)

    # Profile A avoids early mornings -> every stop starts >= 09:30
    assert all(
        stop.start_time >= "09:30"
        for d in plan_a.days
        for stop in d.stops
    )

    # Category personalization: A has more food stops, B has more sights stops
    food_a = [s for d in plan_a.days for s in d.stops if s.category == "food"]
    food_b = [s for d in plan_b.days for s in d.stops if s.category == "food"]
    sights_a = [s for d in plan_a.days for s in d.stops if s.category in {"sights", "temples"}]
    sights_b = [s for d in plan_b.days for s in d.stops if s.category in {"sights", "temples"}]
    assert len(food_a) > len(food_b)
    assert len(sights_b) > len(sights_a)

    # Budget reflects budget_level
    assert plan_a.budget.total_estimate < plan_b.budget.total_estimate

    # Food preference note and stop why <= 160
    assert any("vegetarian" in (s.notes or "").lower() for s in food_a)
    for d in (*plan_a.days, *plan_b.days):
        for s in d.stops:
            assert s.why is not None and 0 < len(s.why) <= 160

    # First assumption records "Planned for: ..."
    assert plan_a.assumptions[0].startswith("Planned for:")
    assert plan_b.assumptions[0].startswith("Planned for:")

    # Explicit prompt overrides profile pace ("packed 2-day trip" wins over relaxed profile)
    override_res = await planner.plan(
        PlanRequest(
            session_id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            prompt="a packed 2-day trip to Hampi",
            travel_profile=profile_a,
        ),
        _noop_report,
    )
    assert isinstance(override_res, Ready)
    assert override_res.itinerary.destination.name == "Hampi"
    assert all(5 <= len(d.stops) <= 6 for d in override_res.itinerary.days)
