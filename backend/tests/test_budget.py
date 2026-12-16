from app.services.planning.ai.budget import compute_budget


def test_budget_mid_trip_2_days_2_travelers():
    budget, warning = compute_budget(
        num_days=2,
        travelers=2,
        budget_level="mid",
        activity_cost_per_person_sum=500.0,
        travel_minutes_by_day=[40, 45],
        budget_total_inr=None,
    )
    assert warning is None
    assert budget.breakdown.stay == 3500.0
    assert budget.breakdown.food == 4000.0
    assert budget.breakdown.transport == 3000.0
    assert budget.breakdown.activities == 1000.0
    assert budget.breakdown.other == 575.0
    assert budget.total_estimate == 12075.0
    assert budget.per_person == 6038.0
    assert budget.note == "Rough estimate for a mid trip in INR."


def test_budget_3_travelers_2_rooms_extra_travel_and_over_budget_warning():
    budget, warning = compute_budget(
        num_days=3,
        travelers=3,
        budget_level="budget",
        activity_cost_per_person_sum=200.0,
        travel_minutes_by_day=[80, 60, 70],  # +20 min, +0 min, +10 min => 30 extra * 15 = 450
        budget_total_inr=10000,
    )
    # nights=2, rooms=2 => stay = 2 * 1500 * 2 = 6000
    assert budget.breakdown.stay == 6000.0
    # food = 3 * 3 * 500 = 4500
    assert budget.breakdown.food == 4500.0
    # transport = 3 * 800 + (20+10)*15 = 2400 + 450 = 2850
    assert budget.breakdown.transport == 2850.0
    # activities = 200 * 3 = 600
    assert budget.breakdown.activities == 600.0
    # subtotal = 13950 => other = 698 => total = 14648
    assert budget.breakdown.other == 698.0
    assert budget.total_estimate == 14648.0
    assert budget.per_person == 4883.0
    assert warning == "This plan is about ₹4,648 over your budget."
