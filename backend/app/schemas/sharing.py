from datetime import date as DateValue
from typing import Any
from pydantic import BaseModel

from app.schemas.common import UtcDatetime


class SharingOut(BaseModel):
    enabled: bool
    url_path: str | None
    show_budget: bool
    enabled_at: UtcDatetime | None
    can_manage: bool


class SharingUpdateIn(BaseModel):
    enabled: bool
    show_budget: bool


class PublicBudgetOut(BaseModel):
    total_estimate: float
    per_person: float
    breakdown: dict[str, float]
    note: str | None = None


class PublicStopOut(BaseModel):
    order: int
    name: str
    category: str
    lat: float
    lon: float
    start_time: str | None
    duration_min: int | None
    travel_from_prev_min: int | None


class PublicDayOut(BaseModel):
    day: int
    date: DateValue | None
    title: str | None
    summary: str | None
    weather: dict[str, Any] | None
    route: dict[str, Any] | None
    stops: list[PublicStopOut]


class PublicTripOut(BaseModel):
    title: str
    destination_name: str | None
    destination_lat: float | None
    destination_lon: float | None
    start_date: DateValue | None
    end_date: DateValue | None
    num_days: int
    travelers: int
    currency: str
    budget: PublicBudgetOut | None = None
    days: list[PublicDayOut]
