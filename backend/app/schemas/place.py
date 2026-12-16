from enum import Enum
from pydantic import BaseModel, Field


class Category(str, Enum):
    food = "food"
    sights = "sights"
    stays = "stays"
    nature = "nature"
    temples = "temples"
    shopping = "shopping"


class CityOut(BaseModel):
    name: str = Field(max_length=200)
    formatted: str = Field(max_length=300)
    lat: float
    lon: float
    place_id: str = Field(max_length=600)


class PlaceOut(BaseModel):
    id: str = Field(max_length=600)
    name: str = Field(max_length=200)
    category: Category
    categories: list[str] = Field(default_factory=list, max_length=10)
    lat: float
    lon: float
    address: str | None = Field(default=None, max_length=300)
    city: str | None = Field(default=None, max_length=120)


class PlaceSearchOut(BaseModel):
    city: CityOut
    category: Category
    results: list[PlaceOut]
    limit: int
    offset: int
    has_more: bool


class PlaceDetailOut(PlaceOut):
    website: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=80)
    opening_hours: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=1000)
    wikipedia: str | None = Field(default=None, max_length=500)
    wheelchair: str | None = Field(default=None, max_length=80)
    internet_access: str | None = Field(default=None, max_length=80)
