import asyncio
from dataclasses import dataclass
import logging
import math
import time
import httpx

from app.core.config import Settings
from app.services.cache import TTLCache
from app.services.geometry import cap_points, round_coords, simplify

logger = logging.getLogger(__name__)

_EARTH_RADIUS_KM = 6371.0
_OSRM_TIMEOUT_SECONDS = 8.0


@dataclass(frozen=True)
class OsrmRoute:
    legs_min: list[int]
    distance_km: float
    duration_min: int
    coordinates: list[list[float]]


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Return great-circle distance in kilometres between two (lat, lon) points."""
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    hav = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(hav)))


def haversine_minutes(a: tuple[float, float], b: tuple[float, float]) -> int:
    """Estimate road travel minutes between two (lat, lon) points at 25 km/h."""
    distance_km = haversine_km(a, b)
    minutes = round((distance_km * 1.4 / 25.0) * 60.0)
    return max(5, int(minutes))


class OsrmClient:
    """Async adapter for OSRM route geometry, distances, and leg durations."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: Settings,
        cache: TTLCache | None = None,
        min_interval_seconds: float = 1.0,
    ) -> None:
        self.http_client = http_client
        self.settings = settings
        self.cache = cache or TTLCache(maxsize=500, ttl=86400)
        self.min_interval_seconds = max(0.0, min_interval_seconds)
        self._throttle_lock = asyncio.Lock()
        self._last_request_at = 0.0

    async def _throttle(self) -> None:
        if self.min_interval_seconds <= 0:
            return
        async with self._throttle_lock:
            now = time.monotonic()
            wait = self.min_interval_seconds - (now - self._last_request_at)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request_at = time.monotonic()

    async def route(
        self,
        points: list[tuple[float, float]],
    ) -> OsrmRoute | None:
        """Fetch a simplified road route for 2–10 (lat, lon) points, or None on error."""
        if len(points) < 2 or len(points) > 10:
            return None

        profile = (self.settings.osrm_profile or "driving").strip() or "driving"
        rounded = tuple((round(lat, 5), round(lon, 5)) for lat, lon in points)
        cache_key = ("osrm_route", profile, rounded)

        cached = await self.cache.get(cache_key)
        if cached is not None:
            return cached

        coords = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in rounded)
        base_url = self.settings.osrm_base_url.strip().rstrip("/")
        url = f"{base_url}/route/v1/{profile}/{coords}"

        await self._throttle()
        try:
            response = await self.http_client.get(
                url,
                params={
                    "overview": "simplified",
                    "geometries": "geojson",
                    "steps": "false",
                    "annotations": "false",
                },
                headers={"User-Agent": self.settings.outbound_user_agent},
                timeout=_OSRM_TIMEOUT_SECONDS,
            )
        except httpx.TimeoutException:
            logger.warning("OSRM timeout points=%s", len(points))
            return None
        except httpx.RequestError as exc:
            logger.warning("OSRM request error err=%s", type(exc).__name__)
            return None

        if response.status_code >= 400:
            logger.warning("OSRM HTTP error status=%s", response.status_code)
            return None

        try:
            payload = response.json()
        except ValueError:
            logger.warning("OSRM returned invalid JSON")
            return None

        if not isinstance(payload, dict) or payload.get("code") != "Ok":
            logger.warning(
                "OSRM non-Ok response code=%s",
                payload.get("code") if isinstance(payload, dict) else None,
            )
            return None

        routes = payload.get("routes")
        if not isinstance(routes, list) or not routes or not isinstance(routes[0], dict):
            return None

        route_obj = routes[0]
        legs = route_obj.get("legs")
        if not isinstance(legs, list) or len(legs) != len(points) - 1:
            return None

        legs_min: list[int] = []
        for leg in legs:
            if not isinstance(leg, dict) or not isinstance(leg.get("duration"), (int, float)):
                return None
            seconds = max(0.0, float(leg["duration"]))
            legs_min.append(max(1, math.ceil(seconds / 60.0)) if seconds > 0 else 0)

        raw_distance = route_obj.get("distance")
        if not isinstance(raw_distance, (int, float)):
            raw_distance = sum(float(leg.get("distance") or 0.0) for leg in legs)
        distance_km = round(max(0.0, float(raw_distance)) / 1000.0, 1)

        raw_duration = route_obj.get("duration")
        if isinstance(raw_duration, (int, float)):
            duration_min = max(0, math.ceil(float(raw_duration) / 60.0))
        else:
            duration_min = sum(legs_min)

        geometry = route_obj.get("geometry")
        raw_coords = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if not isinstance(raw_coords, list) or len(raw_coords) < 2:
            raw_coords = [[lon, lat] for lat, lon in rounded]
        else:
            valid_pairs: list[list[float]] = []
            for pt in raw_coords:
                if (
                    isinstance(pt, (list, tuple))
                    and len(pt) >= 2
                    and isinstance(pt[0], (int, float))
                    and isinstance(pt[1], (int, float))
                    and math.isfinite(pt[0])
                    and math.isfinite(pt[1])
                ):
                    valid_pairs.append([float(pt[0]), float(pt[1])])
            raw_coords = (
                valid_pairs
                if len(valid_pairs) >= 2
                else [[lon, lat] for lat, lon in rounded]
            )

        simplified = cap_points(round_coords(simplify(raw_coords), places=5), max_points=500)
        if len(simplified) < 2:
            simplified = [[lon, lat] for lat, lon in rounded]

        result = OsrmRoute(
            legs_min=legs_min,
            distance_km=distance_km,
            duration_min=duration_min,
            coordinates=simplified,
        )
        await self.cache.set(cache_key, result, ttl=86400)
        return result

    async def leg_durations(
        self,
        points: list[tuple[float, float]],
    ) -> list[int] | None:
        """Return leg durations in whole minutes (len = len(points) - 1), or None on error."""
        if len(points) < 2:
            return []
        osrm_route = await self.route(points)
        return osrm_route.legs_min if osrm_route is not None else None
