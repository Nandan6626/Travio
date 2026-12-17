from typing import Any, Literal
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import UtcDatetime

PaceOption = Literal["relaxed", "balanced", "packed"]
InterestOption = Literal[
    "food",
    "sights",
    "nature",
    "temples",
    "shopping",
    "nightlife",
    "adventure",
    "culture",
]
BudgetLevelOption = Literal["budget", "mid", "premium"]
FoodPrefOption = Literal["any", "vegetarian", "vegan", "jain", "non_veg_lover"]
TravelWithOption = Literal["solo", "partner", "friends", "family", "kids"]
AvoidOption = Literal[
    "long_walks",
    "early_mornings",
    "crowds",
    "spicy_food",
    "long_drives",
]


def _dedupe_list(values: Any) -> Any:
    if not isinstance(values, list):
        return values
    seen: set[Any] = set()
    out: list[Any] = []
    for item in values:
        key = item.strip().lower() if isinstance(item, str) else item
        if key in seen:
            continue
        seen.add(key)
        out.append(key if isinstance(item, str) else item)
    return out


class TravelProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pace: PaceOption
    interests: list[InterestOption] = Field(min_length=1, max_length=4)
    budget_level: BudgetLevelOption
    food_pref: FoodPrefOption
    travel_with: TravelWithOption
    avoid: list[AvoidOption] = Field(default_factory=list, max_length=4)

    @field_validator("interests", "avoid", mode="before")
    @classmethod
    def deduplicate_choices(cls, value: Any) -> Any:
        return _dedupe_list(value)


class TravelProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    pace: PaceOption
    interests: list[InterestOption]
    budget_level: BudgetLevelOption
    food_pref: FoodPrefOption
    travel_with: TravelWithOption
    avoid: list[AvoidOption]
    completed_at: UtcDatetime | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime
