from datetime import date as DateValue
from typing import Annotated, Any, Literal, TypedDict
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.itinerary import Itinerary, Weather
from app.schemas.place import CityOut
from app.services.planning.base import PlanRequest


class TripIntent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    destination: str | None = Field(default=None, max_length=120)
    num_days: int | None = Field(default=None, ge=1, le=14)
    start_date: DateValue | None = None
    travelers: int | None = Field(default=None, ge=1, le=20)
    budget_level: Literal["budget", "mid", "premium"] | None = None
    budget_total_inr: int | None = Field(default=None, ge=0)
    interests: list[Literal["food", "sights", "nature", "temples", "shopping"]] = Field(
        default_factory=list,
        max_length=5,
    )
    pace: Literal["relaxed", "normal", "packed"] | None = None
    must_include: list[Annotated[str, Field(max_length=100)]] = Field(
        default_factory=list,
        max_length=5,
    )
    avoid: list[Annotated[str, Field(max_length=100)]] = Field(
        default_factory=list,
        max_length=5,
    )
    needs_clarification: bool = False
    question: str | None = Field(default=None, max_length=300)


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    place_id: str
    name: str
    category: str
    lat: float
    lon: float
    address: str | None = None
    saved: bool = False


class DraftStop(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_key: str = Field(pattern=r"^c\d{1,3}$")
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    duration_min: int = Field(ge=15, le=480)
    cost_estimate_inr: float = Field(ge=0)
    notes: str = Field(max_length=300)
    why: str | None = Field(default=None, max_length=250)


class DraftDay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: int = Field(ge=1, le=14)
    title: str = Field(min_length=1, max_length=120)
    summary: str = Field(max_length=400)
    stops: list[DraftStop] = Field(min_length=1, max_length=8)


class DraftItinerary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    days: list[DraftDay]
    assumptions: list[Annotated[str, Field(max_length=200)]] = Field(
        default_factory=list,
        max_length=8,
    )


class EditDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    days: list[DraftDay] = Field(default_factory=list)
    assumptions: list[Annotated[str, Field(max_length=200)]] = Field(
        default_factory=list,
        max_length=8,
    )
    summary: str = Field(default="", max_length=300)
    needs_clarification: bool = False
    question: str | None = Field(default=None, max_length=300)


class PlanState(TypedDict, total=False):
    request: PlanRequest
    intent: TripIntent
    city: CityOut
    candidates: dict[str, Candidate]
    weather: list[Weather] | None
    draft: DraftItinerary
    repair_feedback: str | None
    repaired: bool
    itinerary: Itinerary
    warnings: list[str]
    assumptions: list[str]
    outcome: Literal["ready", "needs_input"]
    question: str
    travel_minutes_by_day: dict[int, int]
    day_routes: dict[int, Any]
    budget: Any
    raw_json_fallback_used: bool
    stop_payloads: dict[int, list[dict[str, Any]]]
    current_draft: DraftItinerary
    edit_summary: str | None
    preserved_day_weather: dict[int, Weather | None]
