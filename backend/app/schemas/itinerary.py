from datetime import date as DateValue
import math
import re
from typing import Annotated, Any, Literal
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class ItineraryInvalid(Exception):
    """Raised when an itinerary fails schema or structural validation."""


def _validate_lat_lon(lat: float, lon: float) -> None:
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise ValueError("Coordinates must be finite numbers")
    if lat < -90 or lat > 90:
        raise ValueError("Latitude must be between -90 and 90")
    if lon < -180 or lon > 180:
        raise ValueError("Longitude must be between -180 and 180")
    if lat == 0 and lon == 0:
        raise ValueError("Coordinates cannot both be 0")


class Destination(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=80)
    lat: float
    lon: float

    @model_validator(mode="after")
    def check_coords(self) -> "Destination":
        _validate_lat_lon(self.lat, self.lon)
        return self


class BudgetBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stay: float = Field(ge=0)
    food: float = Field(ge=0)
    transport: float = Field(ge=0)
    activities: float = Field(ge=0)
    other: float = Field(ge=0)


class Budget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_estimate: float = Field(ge=0)
    per_person: float = Field(ge=0)
    breakdown: BudgetBreakdown
    note: str | None = Field(default=None, max_length=300)


class Weather(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=80)
    temp_min_c: float
    temp_max_c: float
    rain_chance_pct: float = Field(ge=0, le=100)
    source: Literal["open-meteo", "estimate"]


class Stop(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=40)
    order: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=200)
    category: Literal[
        "food",
        "sights",
        "stays",
        "nature",
        "temples",
        "shopping",
        "transport",
        "other",
    ]
    lat: float
    lon: float
    start_time: str | None = None
    duration_min: int | None = Field(default=None, ge=0, le=720)
    travel_from_prev_min: int | None = Field(default=None, ge=0, le=600)
    cost_estimate: float | None = Field(default=None, ge=0)
    cost_kind: Literal["estimated", "verified"] = "estimated"
    notes: str | None = Field(default=None, max_length=500)
    why: str | None = Field(default=None, max_length=160)
    place_id: str | None = Field(default=None, max_length=600)

    @field_validator("start_time")
    @classmethod
    def check_start_time(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _TIME_RE.match(value):
            raise ValueError("start_time must be HH:MM (24-hour format)")
        return value

    @model_validator(mode="after")
    def check_coords(self) -> "Stop":
        _validate_lat_lon(self.lat, self.lon)
        return self


class DayRoute(BaseModel):
    model_config = ConfigDict(extra="forbid")

    coordinates: list[list[float]] = Field(min_length=2, max_length=500)
    distance_km: float | None = Field(default=None, ge=0)
    duration_min: int | None = Field(default=None, ge=0)
    source: Literal["osrm", "estimate"]

    @field_validator("coordinates")
    @classmethod
    def check_coordinates(cls, value: list[list[float]]) -> list[list[float]]:
        cleaned: list[list[float]] = []
        for pt in value:
            if not isinstance(pt, list) or len(pt) != 2:
                raise ValueError("Each route point must be a [lon, lat] pair")
            lon, lat = pt[0], pt[1]
            if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
                raise ValueError("Route coordinates must be numbers")
            _validate_lat_lon(float(lat), float(lon))
            cleaned.append([float(lon), float(lat)])
        return cleaned


class Day(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: int = Field(ge=1, le=14)
    date: DateValue | None = None
    title: str = Field(min_length=1, max_length=120)
    summary: str = Field(max_length=500)
    weather: Weather | None = None
    stops: list[Stop] = Field(default_factory=list, max_length=10)
    route: DayRoute | None = None


class Itinerary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    title: str = Field(min_length=1, max_length=120)
    destination: Destination
    start_date: DateValue | None = None
    num_days: int = Field(ge=1, le=14)
    travelers: int = Field(ge=1, le=20)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    budget: Budget | None = None
    days: list[Day]
    warnings: list[Annotated[str, Field(max_length=300)]] = Field(
        default_factory=list,
        max_length=20,
    )
    assumptions: list[Annotated[str, Field(max_length=300)]] = Field(
        default_factory=list,
        max_length=20,
    )

    @model_validator(mode="after")
    def check_structure(self) -> "Itinerary":
        if len(self.days) != self.num_days:
            raise ValueError("days length must equal num_days")

        expected_days = list(range(1, self.num_days + 1))
        actual_days = [d.day for d in self.days]
        if actual_days != expected_days:
            raise ValueError("day numbers must be sequential starting at 1")

        seen_stop_ids: set[str] = set()
        for day in self.days:
            expected_orders = list(range(1, len(day.stops) + 1))
            actual_orders = [s.order for s in day.stops]
            if actual_orders != expected_orders:
                raise ValueError(
                    f"stop orders on day {day.day} must be sequential starting at 1"
                )
            for stop in day.stops:
                if stop.id in seen_stop_ids:
                    raise ValueError(f"duplicate stop id: {stop.id}")
                seen_stop_ids.add(stop.id)

        return self


ITINERARY_JSON_SCHEMA: dict[str, Any] = Itinerary.model_json_schema()


def validate_itinerary(data: dict[str, Any] | Itinerary) -> Itinerary:
    """Validate raw itinerary data and raise ItineraryInvalid on error."""
    try:
        if isinstance(data, Itinerary):
            return Itinerary.model_validate(data.model_dump(mode="python"))
        return Itinerary.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(p) for p in first.get("loc", []))
        msg = first.get("msg", "Invalid itinerary")
        reason = f"{loc}: {msg}" if loc else msg
        raise ItineraryInvalid(reason[:200]) from exc
