import math
from typing import Any, Literal
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import UtcDatetime

SavedCategory = Literal[
    "food",
    "sights",
    "stays",
    "nature",
    "temples",
    "shopping",
    "transport",
    "other",
]
SavedSource = Literal["explore", "plan", "trip", "manual"]


def _clean_opt_text(value: Any) -> Any:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return value


class SavedPlaceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    place_id: str | None = Field(default=None, max_length=600)
    name: str = Field(min_length=1, max_length=200)
    category: SavedCategory
    lat: float
    lon: float
    address: str | None = Field(default=None, max_length=300)
    city: str | None = Field(default=None, max_length=120)
    collection: str | None = Field(default=None, max_length=60)
    note: str | None = Field(default=None, max_length=500)
    source: SavedSource = "explore"

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("place_id", "address", "city", "collection", "note", mode="before")
    @classmethod
    def strip_optionals(cls, value: Any) -> Any:
        return _clean_opt_text(value)

    @model_validator(mode="after")
    def validate_coords(self) -> "SavedPlaceIn":
        if not (math.isfinite(self.lat) and math.isfinite(self.lon)):
            raise ValueError("Coordinates must be finite numbers")
        if self.lat < -90 or self.lat > 90:
            raise ValueError("Latitude must be between -90 and 90")
        if self.lon < -180 or self.lon > 180:
            raise ValueError("Longitude must be between -180 and 180")
        if self.lat == 0 and self.lon == 0:
            raise ValueError("Coordinates cannot both be 0")
        return self


class SavedPlaceUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    collection: str | None = Field(default=None, max_length=60)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("collection", "note", mode="before")
    @classmethod
    def strip_fields(cls, value: Any) -> Any:
        return _clean_opt_text(value)


class SavedPlaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    place_key: str
    place_id: str | None = None
    name: str
    category: SavedCategory
    lat: float
    lon: float
    address: str | None = None
    city: str | None = None
    collection: str | None = None
    note: str | None = None
    source: SavedSource
    created_at: UtcDatetime
    updated_at: UtcDatetime


class SavedListOut(BaseModel):
    items: list[SavedPlaceOut]
    has_more: bool


class CollectionCountOut(BaseModel):
    name: str
    count: int


class CollectionsOut(BaseModel):
    collections: list[CollectionCountOut]
    all: int


class SavedLookupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    place_keys: list[str] = Field(max_length=200)

    @field_validator("place_keys", mode="before")
    @classmethod
    def clean_keys(cls, value: Any) -> Any:
        if not isinstance(value, list):
            return value
        out: list[str] = []
        seen: set[str] = set()
        for k in value:
            if not isinstance(k, str):
                continue
            s = k.strip()
            if s and s not in seen and len(s) <= 80:
                seen.add(s)
                out.append(s)
        return out


class SavedLookupOut(BaseModel):
    saved: dict[str, uuid.UUID]
