from datetime import date, datetime
from typing import Annotated, Literal
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import UtcDatetime

IATA_PATTERN = r"^[A-Za-z]{3}$"


class AirportOut(BaseModel):
    iata: str
    name: str
    city: str
    state: str
    lat: float
    lon: float
    keywords: list[str] = []


class NearestAirportOut(AirportOut):
    distance_km: float


class AirportListOut(BaseModel):
    items: list[AirportOut]


class NearestAirportListOut(BaseModel):
    items: list[NearestAirportOut]


class FlightSliceOut(BaseModel):
    origin_iata: str
    destination_iata: str
    departure_at: UtcDatetime | None = None
    arrival_at: UtcDatetime | None = None
    duration: str | None = None
    duration_min: int | None = None
    stops: int = 0
    carrier_names: list[str] = []
    operating_carrier_names: list[str] = []
    flight_numbers: list[str] = []


class FlightConditionsOut(BaseModel):
    refundable_before_departure: bool | None = None
    changeable_before_departure: bool | None = None


class FlightOfferOut(BaseModel):
    offer_id: str
    live_mode: bool = False
    owner_name: str
    owner_iata: str | None = None
    total_amount: str
    total_currency: str
    expires_at: UtcDatetime
    expired: bool = False
    available: bool = True
    slices: list[FlightSliceOut] = []
    conditions: FlightConditionsOut = Field(default_factory=FlightConditionsOut)


class FlightSearchIn(BaseModel):
    origin: Annotated[str, Field(pattern=IATA_PATTERN)]
    destination: Annotated[str, Field(pattern=IATA_PATTERN)]
    departure_date: date
    return_date: date | None = None
    adults: int = Field(default=1, ge=1, le=9)
    cabin_class: Literal["economy", "premium_economy", "business", "first"] = "economy"

    @field_validator("origin", "destination")
    @classmethod
    def upper_iata(cls, value: str) -> str:
        return value.strip().upper()

    @model_validator(mode="after")
    def validate_route_and_dates(self):
        if self.origin == self.destination:
            raise ValueError("Origin and destination airports must be different")
        if self.return_date is not None and self.return_date < self.departure_date:
            raise ValueError("Return date cannot be earlier than departure date")
        return self


class FlightSearchOut(BaseModel):
    live_mode: bool = False
    test_mode: bool = True
    offers: list[FlightOfferOut]


class FlightSaveIn(BaseModel):
    offer_id: str = Field(min_length=3, max_length=120)

    @field_validator("offer_id")
    @classmethod
    def strip_offer_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("offer_id is required")
        return cleaned


class TripFlightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trip_id: uuid.UUID
    offer_id: str
    live_mode: bool
    owner_name: str
    owner_iata: str | None = None
    total_amount: str
    total_currency: str
    expires_at: UtcDatetime
    last_checked_at: UtcDatetime
    expired: bool
    available: bool
    slices: list[FlightSliceOut] = []
    conditions: FlightConditionsOut = Field(default_factory=FlightConditionsOut)
    departure_at: UtcDatetime | None = None
    return_at: UtcDatetime | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class TripStayCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=300)
    place_id: str | None = Field(default=None, max_length=160)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    check_in: date
    check_out: date
    price_total: float | None = Field(default=None, ge=0, le=10_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=8)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("name", "address", "place_id", "notes")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, value: str) -> str:
        return value.strip().upper()

    @model_validator(mode="after")
    def validate_dates_and_coords(self):
        if self.check_out <= self.check_in:
            raise ValueError("Check-out date must be after check-in date")
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Provide both lat and lon or neither")
        return self


class TripStayUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    address: str | None = Field(default=None, max_length=300)
    place_id: str | None = Field(default=None, max_length=160)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    check_in: date | None = None
    check_out: date | None = None
    price_total: float | None = Field(default=None, ge=0, le=10_000_000)
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("name", "address", "place_id", "notes")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class TripStayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    trip_id: uuid.UUID
    name: str
    address: str | None = None
    place_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    check_in: date
    check_out: date
    nights: int
    price_total: float | None = None
    currency: str
    notes: str | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class TripTravelOut(BaseModel):
    trip_id: uuid.UUID
    test_mode: bool = True
    duffel_configured: bool = False
    flights: list[TripFlightOut] = []
    stays: list[TripStayOut] = []
    warnings: list[str] = []
