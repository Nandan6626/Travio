import math
from app.schemas.itinerary import Budget, BudgetBreakdown

_STAY_PER_NIGHT_INR = {
    "budget": 1500,
    "mid": 3500,
    "premium": 8000,
}
_FOOD_PER_PERSON_DAY_INR = {
    "budget": 500,
    "mid": 1000,
    "premium": 2500,
}
_TRANSPORT_BASE_PER_DAY_INR = {
    "budget": 800,
    "mid": 1500,
    "premium": 3500,
}


def compute_budget(
    *,
    num_days: int,
    travelers: int,
    budget_level: str,
    activity_cost_per_person_sum: float,
    travel_minutes_by_day: list[int],
    budget_total_inr: int | None = None,
) -> tuple[Budget, str | None]:
    """Compute a deterministic INR trip budget estimate and optional over-budget warning."""
    level = budget_level if budget_level in _STAY_PER_NIGHT_INR else "mid"
    safe_days = max(1, num_days)
    safe_travelers = max(1, travelers)

    nights = max(safe_days - 1, 1)
    rooms = math.ceil(safe_travelers / 2)
    stay = float(nights * _STAY_PER_NIGHT_INR[level] * rooms)

    food = float(safe_days * safe_travelers * _FOOD_PER_PERSON_DAY_INR[level])

    transport = 0.0
    for day_idx in range(safe_days):
        day_minutes = travel_minutes_by_day[day_idx] if day_idx < len(travel_minutes_by_day) else 0
        extra_minutes = max(0, day_minutes - 60)
        transport += _TRANSPORT_BASE_PER_DAY_INR[level] + extra_minutes * 15
    transport = float(round(transport))

    activities = float(round(max(0.0, activity_cost_per_person_sum) * safe_travelers))

    subtotal = stay + food + transport + activities
    other = float(round(subtotal * 0.05))
    total = float(round(subtotal + other))
    per_person = float(round(total / safe_travelers))

    warning: str | None = None
    if budget_total_inr is not None and budget_total_inr > 0:
        if total > budget_total_inr * 1.15:
            over_by = int(round(total - budget_total_inr))
            warning = f"This plan is about ₹{over_by:,} over your budget."

    budget = Budget(
        total_estimate=total,
        per_person=per_person,
        breakdown=BudgetBreakdown(
            stay=stay,
            food=food,
            transport=transport,
            activities=activities,
            other=other,
        ),
        note=f"Rough estimate for a {level} trip in INR.",
    )
    return budget, warning
