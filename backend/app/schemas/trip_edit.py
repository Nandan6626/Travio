import math
import re
from typing import Any, Literal
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import UtcDatetime

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

ItemCategory = Literal[
    "food",
    "sights",
    "stays",
    "nature",
    "temples",
    "shopping",
    "transport",
    "other",
]


def _strip_optional(value: Any, *, empty_to_none: bool = False) -> Any:
    if isinstance(value, str):
        cleaned = value.strip()
        if empty_to_none and cleaned == "":
            return None
        return cleaned
    return value


def _validate_start_time(value: Any) -> str | None:
    cleaned = _strip_optional(value, empty_to_none=True)
    if cleaned is None:
        return None
    if not isinstance(cleaned, str) or not _TIME_RE.match(cleaned):
        raise ValueError("start_time must be HH:MM (24-hour format)")
    return cleaned


class DayCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_updated_at: UtcDatetime
    title: str | None = Field(default=None, max_length=120)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Any) -> Any:
        return _strip_optional(value, empty_to_none=True)


class DayUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_updated_at: UtcDatetime
    title: str | None = Field(default=None, min_length=1, max_length=120)
    summary: str | None = Field(default=None, max_length=500)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: Any) -> Any:
        return _strip_optional(value)

    @field_validator("summary", mode="before")
    @classmethod
    def clean_summary(cls, value: Any) -> Any:
        return _strip_optional(value, empty_to_none=True)


class ItemCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_updated_at: UtcDatetime
    name: str = Field(min_length=1, max_length=200)
    category: ItemCategory
    lat: float
    lon: float
    place_id: str | None = Field(default=None, max_length=600)
    start_time: str | None = None
    duration_min: int | None = Field(default=None, ge=0, le=720)
    cost_estimate: float | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=500)
    position: int | None = Field(default=None, ge=1)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: Any) -> Any:
        return _strip_optional(value)

    @field_validator("notes", "place_id", mode="before")
    @classmethod
    def clean_optional_text(cls, value: Any) -> Any:
        return _strip_optional(value, empty_to_none=True)

    @field_validator("start_time", mode="before")
    @classmethod
    def clean_start_time(cls, value: Any) -> str | None:
        return _validate_start_time(value)

    @model_validator(mode="after")
    def validate_coordinates(self) -> "ItemCreateIn":
        if not (math.isfinite(self.lat) and math.isfinite(self.lon)):
            raise ValueError("Coordinates must be finite numbers")
        if self.lat < -90 or self.lat > 90:
            raise ValueError("Latitude must be between -90 and 90")
        if self.lon < -180 or self.lon > 180:
            raise ValueError("Longitude must be between -180 and 180")
        if self.lat == 0 and self.lon == 0:
            raise ValueError("Coordinates cannot both be 0")
        return self


class ItemUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_updated_at: UtcDatetime
    name: str | None = Field(default=None, min_length=1, max_length=200)
    start_time: str | None = None
    duration_min: int | None = Field(default=None, ge=0, le=720)
    cost_estimate: float | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: Any) -> Any:
        return _strip_optional(value)

    @field_validator("notes", mode="before")
    @classmethod
    def clean_notes(cls, value: Any) -> Any:
        return _strip_optional(value, empty_to_none=True)

    @field_validator("start_time", mode="before")
    @classmethod
    def clean_start_time(cls, value: Any) -> str | None:
        return _validate_start_time(value)


class DayOrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_updated_at: UtcDatetime
    item_ids: list[uuid.UUID]
