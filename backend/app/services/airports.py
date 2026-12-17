from functools import lru_cache
import json
from pathlib import Path
from typing import TypedDict

from app.services.osrm import haversine_km

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "airports_in.json"


class AirportRecord(TypedDict):
    iata: str
    name: str
    city: str
    state: str
    lat: float
    lon: float
    keywords: list[str]


@lru_cache
def _load_airports() -> tuple[AirportRecord, ...]:
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return tuple(raw)


def _match_rank(airport: AirportRecord, q_lower: str, q_upper: str) -> int | None:
    iata = airport["iata"].upper()
    city = airport["city"].lower()
    name = airport["name"].lower()
    state = airport["state"].lower()
    keywords = [k.lower() for k in airport.get("keywords", [])]

    if iata == q_upper:
        return 0
    if iata.startswith(q_upper):
        return 1
    if city.startswith(q_lower):
        return 2
    if q_lower in city or any(q_lower in kw for kw in keywords):
        return 3
    if q_lower in name or q_lower in state:
        return 4
    return None


def search_airports(q: str | None = None, *, limit: int = 20) -> list[dict]:
    """Filter bundled Indian airports by IATA code, city, airport name, state, or region keyword."""
    airports = _load_airports()
    cleaned = (q or "").strip()
    if not cleaned:
        return [dict(a) for a in airports[:limit]]

    q_lower = cleaned.lower()
    q_upper = cleaned.upper()
    ranked: list[tuple[int, int, dict]] = []
    for idx, airport in enumerate(airports):
        rank = _match_rank(airport, q_lower, q_upper)
        if rank is not None:
            ranked.append((rank, idx, dict(airport)))

    ranked.sort(key=lambda entry: (entry[0], entry[1]))
    return [entry[2] for entry in ranked[:limit]]


def get_airport_by_iata(iata: str) -> dict | None:
    """Return an airport dict by 3-letter IATA code if present in the bundled list."""
    code = iata.strip().upper()
    for airport in _load_airports():
        if airport["iata"].upper() == code:
            return dict(airport)
    return None


def nearest_airports(lat: float, lon: float, *, limit: int = 3) -> list[dict]:
    """Return the nearest bundled Indian airports sorted by great-circle distance."""
    with_distance: list[dict] = []
    for airport in _load_airports():
        dist = round(haversine_km((lat, lon), (airport["lat"], airport["lon"])), 1)
        entry = dict(airport)
        entry["distance_km"] = dist
        with_distance.append(entry)

    with_distance.sort(key=lambda item: item["distance_km"])
    return with_distance[:limit]
