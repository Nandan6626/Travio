from datetime import date as DateValue
from typing import Any, Literal
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import UtcDatetime


def _strip_str(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip()
    return value


class TripCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    start_date: DateValue | None = None
    travelers: int = Field(default=2, ge=1, le=20)
    destination_name: str | None = Field(default=None, max_length=120)

    @field_validator("destination_name", mode="before")
    @classmethod
    def clean_destination(cls, value: Any) -> Any:
        cleaned = _strip_str(value)
        return None if cleaned == "" else cleaned

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Any) -> Any:
        return _strip_str(value)


class TripUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_updated_at: UtcDatetime | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    start_date: DateValue | None = None
    travelers: int | None = Field(default=None, ge=1, le=20)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Any) -> Any:
        return _strip_str(value)


class TripItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    position: int
    name: str
    category: str
    lat: float
    lon: float
    start_time: str | None
    duration_min: int | None
    travel_from_prev_min: int | None
    cost_estimate: float | None
    cost_kind: str
    notes: str | None
    place_id: str | None


class TripDayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    day_number: int
    date: DateValue | None
    title: str | None
    summary: str | None
    weather: dict[str, Any] | None
    route: dict[str, Any] | None
    items: list[TripItemOut]


class TripTabCountsOut(BaseModel):
    upcoming: int
    past: int
    undated: int


class TripSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    destination_name: str | None
    start_date: DateValue | None
    end_date: DateValue | None
    num_days: int
    travelers: int
    my_role: str
    owner_name: str = "Travio traveller"
    day_count: int
    stop_count: int
    member_count: int = 1
    status: Literal["upcoming", "ongoing", "past", "undated"] = "undated"
    days_until: int | None = None
    updated_at: UtcDatetime


class TripListOut(BaseModel):
    items: list[TripSummaryOut]
    limit: int
    offset: int
    has_more: bool
    counts: TripTabCountsOut


class TripDetailOut(TripSummaryOut):
    currency: str
    budget: dict[str, Any] | None
    destination_lat: float | None
    destination_lon: float | None
    source_session_id: uuid.UUID | None
    created_at: UtcDatetime
    days: list[TripDayOut]


class ApplyNewTripIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=120)
    start_date: DateValue | None = None

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Any) -> Any:
        cleaned = _strip_str(value)
        return None if cleaned == "" else cleaned


class ApplyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: Literal["new", "existing"]
    trip_id: uuid.UUID | None = None
    new_trip: ApplyNewTripIn | None = None
    on_conflict: Literal["fail", "replace_days"] = "fail"

    @model_validator(mode="after")
    def validate_target(self) -> "ApplyIn":
        if self.target == "existing" and self.trip_id is None:
            raise ValueError("trip_id is required when target is 'existing'")
        return self


class ApplyOut(BaseModel):
    trip_id: uuid.UUID
    created: bool
    replaced_days: list[int]
    days_added: int
    items_added: int
