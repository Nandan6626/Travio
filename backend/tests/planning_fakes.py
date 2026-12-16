from collections.abc import Callable
from datetime import date
import json
from typing import Any
import httpx
from pydantic import BaseModel

from app.core.config import Settings
from app.services.cache import TTLCache
from app.services.geoapify import GeoapifyClient
from app.services.llm import LlmError
from app.services.osrm import OsrmClient
from app.services.weather import OpenMeteoClient


class FakeLlm:
    """In-memory queued fake implementing LlmClientProtocol for deterministic tests."""

    def __init__(
        self,
        responses: list[BaseModel | Exception],
        *,
        max_calls: int = 4,
        input_tokens_per_call: int = 450,
        output_tokens_per_call: int = 320,
    ) -> None:
        self._responses = list(responses)
        self.max_calls = max_calls
        self.input_tokens_per_call = input_tokens_per_call
        self.output_tokens_per_call = output_tokens_per_call
        self.call_count = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.calls: list[dict[str, Any]] = []

    async def structured(
        self,
        system: str,
        user: str,
        schema: type[BaseModel],
        *,
        purpose: str,
    ) -> BaseModel:
        if self.call_count >= self.max_calls:
            raise LlmError("too_many_calls", "LLM call limit reached for plan.")
        self.call_count += 1
        self.calls.append(
            {
                "system": system,
                "user": user,
                "schema": schema.__name__,
                "purpose": purpose,
            }
        )
        if not self._responses:
            raise AssertionError(f"FakeLlm ran out of responses on call #{self.call_count} ({purpose})")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        self.total_input_tokens += self.input_tokens_per_call
        self.total_output_tokens += self.output_tokens_per_call
        return item


def make_geoapify_mock_handler(
    *,
    cities: dict[str, dict[str, Any]] | None = None,
    places_by_category: dict[str, list[dict[str, Any]]] | None = None,
) -> Callable[[httpx.Request], httpx.Response]:
    """Return an httpx.MockTransport handler for Geoapify geocoding and place search."""
    city_map = cities or {
        "goa": {
            "place_id": "city-goa-1",
            "city": "Goa",
            "name": "Goa",
            "formatted": "Goa, India",
            "lat": 15.4909,
            "lon": 73.8278,
            "rank": {"confidence": 0.95},
        },
        "mysuru": {
            "place_id": "city-mysuru-1",
            "city": "Mysuru",
            "name": "Mysuru",
            "formatted": "Mysuru, Karnataka, India",
            "lat": 12.2958,
            "lon": 76.6394,
            "rank": {"confidence": 0.95},
        },
    }

    default_places = places_by_category or {
        "catering.": [
            {
                "properties": {
                    "place_id": "geo-food-1",
                    "name": "Viva Panjim",
                    "categories": ["catering.restaurant"],
                    "lat": 15.4963,
                    "lon": 73.8299,
                    "formatted": "Fontainhas, Panaji, Goa",
                }
            },
            {
                "properties": {
                    "place_id": "geo-food-2",
                    "name": "Thalassa Taverna",
                    "categories": ["catering.restaurant"],
                    "lat": 15.6126,
                    "lon": 73.7495,
                    "formatted": "Siolim, Goa",
                }
            },
            {
                "properties": {
                    "place_id": "geo-food-3",
                    "name": "Vinayak Family Restaurant",
                    "categories": ["catering.restaurant"],
                    "lat": 15.5880,
                    "lon": 73.7810,
                    "formatted": "Assagao, Goa",
                }
            },
            {
                "properties": {
                    "place_id": "geo-food-4",
                    "name": "Cafe Bodega",
                    "categories": ["catering.cafe"],
                    "lat": 15.4945,
                    "lon": 73.8270,
                    "formatted": "Altinho, Panaji, Goa",
                }
            },
        ],
        "tourism.": [
            {
                "properties": {
                    "place_id": "geo-sight-1",
                    "name": "Fort Aguada",
                    "categories": ["tourism.sights"],
                    "lat": 15.4924,
                    "lon": 73.7737,
                    "formatted": "Sinquerim, Goa",
                }
            },
            {
                "properties": {
                    "place_id": "geo-sight-2",
                    "name": "Fontainhas Quarter",
                    "categories": ["tourism.sights"],
                    "lat": 15.4959,
                    "lon": 73.8305,
                    "formatted": "Panaji, Goa",
                }
            },
            {
                "properties": {
                    "place_id": "geo-sight-3",
                    "name": "Chapora Fort",
                    "categories": ["tourism.sights"],
                    "lat": 15.6063,
                    "lon": 73.7367,
                    "formatted": "Vagator, Goa",
                }
            },
        ],
        "leisure.park": [
            {
                "properties": {
                    "place_id": "geo-nature-1",
                    "name": "Candolim Beach",
                    "categories": ["natural"],
                    "lat": 15.5180,
                    "lon": 73.7626,
                    "formatted": "Candolim, Goa",
                }
            },
            {
                "properties": {
                    "place_id": "geo-nature-2",
                    "name": "Anjuna Beach",
                    "categories": ["natural"],
                    "lat": 15.5736,
                    "lon": 73.7407,
                    "formatted": "Anjuna, Goa",
                }
            },
            {
                "properties": {
                    "place_id": "geo-nature-3",
                    "name": "Baga Beach",
                    "categories": ["natural"],
                    "lat": 15.5553,
                    "lon": 73.7517,
                    "formatted": "Baga, Goa",
                }
            },
        ],
        "accommodation": [
            {
                "properties": {
                    "place_id": "geo-stay-1",
                    "name": "Panjim Inn",
                    "categories": ["accommodation.hotel"],
                    "lat": 15.4960,
                    "lon": 73.8300,
                    "formatted": "Panaji, Goa",
                }
            }
        ],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/v1/geocode/search":
            text = (request.url.params.get("text") or "").strip().lower()
            match = city_map.get(text)
            return httpx.Response(200, json={"results": [match] if match else []})

        if path == "/v2/places":
            cats = request.url.params.get("categories") or ""
            for prefix, features in default_places.items():
                if prefix in cats:
                    return httpx.Response(200, json={"features": features})
            return httpx.Response(200, json={"features": []})

        return httpx.Response(404, json={"error": "not mocked"})

    return handler


def make_osrm_mock_handler(
    *,
    fail: bool = False,
    seconds_per_leg: float = 900.0,
    meters_per_leg: float = 4200.0,
    captured_headers: list[dict[str, str]] | None = None,
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        if captured_headers is not None:
            captured_headers.append(dict(request.headers))
        if fail:
            return httpx.Response(503, json={"code": "NoRoute"})
        coords_part = request.url.path.rsplit("/", 1)[-1]
        raw_pairs = [p for p in coords_part.split(";") if "," in p]
        points: list[list[float]] = []
        for pair in raw_pairs:
            lon_s, lat_s = pair.split(",", 1)
            points.append([float(lon_s), float(lat_s)])

        geom_coords: list[list[float]] = []
        for idx, pt in enumerate(points):
            geom_coords.append(pt)
            if idx + 1 < len(points):
                nxt = points[idx + 1]
                geom_coords.append([(pt[0] + nxt[0]) / 2.0 + 0.001, (pt[1] + nxt[1]) / 2.0])

        num_legs = max(0, len(points) - 1)
        legs = [{"duration": seconds_per_leg, "distance": meters_per_leg} for _ in range(num_legs)]
        return httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "distance": meters_per_leg * num_legs,
                        "duration": seconds_per_leg * num_legs,
                        "legs": legs,
                        "geometry": {
                            "type": "LineString",
                            "coordinates": geom_coords,
                        },
                    }
                ],
            },
        )

    return handler


def make_weather_mock_handler(
    *,
    fail: bool = False,
    rain_pct: float = 20.0,
    weather_code: int = 1,
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            return httpx.Response(502, json={"error": True})
        start = date.fromisoformat(request.url.params["start_date"])
        end = date.fromisoformat(request.url.params["end_date"])
        num_days = (end - start).days + 1
        return httpx.Response(
            200,
            json={
                "daily": {
                    "time": [str(start) for _ in range(num_days)],
                    "temperature_2m_min": [22.0] * num_days,
                    "temperature_2m_max": [31.0] * num_days,
                    "precipitation_probability_max": [rain_pct] * num_days,
                    "weather_code": [weather_code] * num_days,
                }
            },
        )

    return handler


def build_test_ai_settings(**overrides) -> Settings:
    defaults = {
        "planner_backend": "ai",
        "openai_api_key": "sk-test-dummy",
        "openai_model": "gpt-6-luna",
        "geoapify_api_key": "geo-test-dummy",
        "ai_max_llm_calls_per_plan": 4,
        "ai_max_days": 7,
        "ai_max_candidates": 60,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def make_test_clients(
    settings: Settings,
    *,
    geoapify_handler: Callable[[httpx.Request], httpx.Response] | None = None,
    osrm_handler: Callable[[httpx.Request], httpx.Response] | None = None,
    weather_handler: Callable[[httpx.Request], httpx.Response] | None = None,
    clock: Callable[[], date] = date.today,
) -> tuple[GeoapifyClient, OsrmClient, OpenMeteoClient]:
    geo_http = httpx.AsyncClient(
        base_url=settings.geoapify_base_url,
        transport=httpx.MockTransport(geoapify_handler or make_geoapify_mock_handler()),
    )
    osrm_http = httpx.AsyncClient(
        transport=httpx.MockTransport(osrm_handler or make_osrm_mock_handler()),
    )
    weather_http = httpx.AsyncClient(
        transport=httpx.MockTransport(weather_handler or make_weather_mock_handler()),
    )
    geo = GeoapifyClient(
        http_client=geo_http,
        settings=settings,
        geocode_cache=TTLCache(maxsize=100, ttl=300),
        places_cache=TTLCache(maxsize=100, ttl=300),
    )
    osrm = OsrmClient(
        http_client=osrm_http,
        settings=settings,
        cache=TTLCache(maxsize=100, ttl=300),
        min_interval_seconds=0.0,
    )
    weather = OpenMeteoClient(
        http_client=weather_http,
        settings=settings,
        clock=clock,
    )
    return geo, osrm, weather
