import logging
from typing import Any
from urllib.parse import quote
import httpx

from app.core.config import Settings
from app.schemas.place import Category, CityOut, PlaceDetailOut, PlaceOut
from app.services.cache import TTLCache

logger = logging.getLogger(__name__)

CATEGORY_MAP: dict[Category, str] = {
    Category.food: "catering.restaurant,catering.cafe",
    Category.sights: "tourism.sights,tourism.attraction",
    Category.stays: "accommodation",
    Category.nature: "leisure.park,natural",
    Category.temples: "religion.place_of_worship",
    Category.shopping: "commercial.shopping_mall",
}


class GeoapifyNotConfigured(Exception):
    """Raised when GEOAPIFY_API_KEY is missing."""


class GeoapifyUnavailable(Exception):
    """Raised when Geoapify fails, times out, or rejects requests."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _truncate(value: Any, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return cleaned[:limit]


def _safe_http_url(value: Any, limit: int = 500) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        return None
    return cleaned[:limit]


def _format_wikipedia(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.startswith("http://") or cleaned.startswith("https://"):
        return cleaned[:500]
    if ":" in cleaned:
        lang, title = cleaned.split(":", 1)
        lang_clean = lang.strip()
        title_clean = title.strip().replace(" ", "_")
        if lang_clean.isalpha() and title_clean:
            return f"https://{lang_clean}.wikipedia.org/wiki/{quote(title_clean)}"[:500]
    return None


def _format_facility(value: Any) -> str | None:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, str):
        return _truncate(value, 80)
    if isinstance(value, dict):
        if "wheelchair" in value:
            return _format_facility(value["wheelchair"])
        if "internet_access" in value:
            return _format_facility(value["internet_access"])
    return None


def _infer_category(raw_categories: list[str]) -> Category:
    joined = ",".join(raw_categories)
    if "catering." in joined:
        return Category.food
    if "accommodation" in joined:
        return Category.stays
    if "leisure.park" in joined or "natural" in joined:
        return Category.nature
    if "religion." in joined:
        return Category.temples
    if "commercial.shopping" in joined:
        return Category.shopping
    return Category.sights


def _extract_coords(feature: dict[str, Any], props: dict[str, Any]) -> tuple[float, float] | None:
    lat = props.get("lat")
    lon = props.get("lon")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        return float(lat), float(lon)
    geom = feature.get("geometry")
    if isinstance(geom, dict):
        coords = geom.get("coordinates")
        if (
            isinstance(coords, list)
            and len(coords) >= 2
            and isinstance(coords[0], (int, float))
            and isinstance(coords[1], (int, float))
        ):
            return float(coords[1]), float(coords[0])
    return None


class GeoapifyClient:
    """Async adapter around Geoapify Geocoding, Places, and Place Details APIs."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: Settings,
        geocode_cache: TTLCache,
        places_cache: TTLCache,
    ) -> None:
        self.http_client = http_client
        self.settings = settings
        self.geocode_cache = geocode_cache
        self.places_cache = places_cache

    async def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        api_key = self.settings.geoapify_api_key.strip()
        if not api_key:
            raise GeoapifyNotConfigured("GEOAPIFY_API_KEY is not configured")

        request_params = {**params, "apiKey": api_key}
        try:
            response = await self.http_client.get(path, params=request_params)
        except httpx.TimeoutException as exc:
            logger.warning("Geoapify timeout path=%s", path)
            raise GeoapifyUnavailable("timeout") from exc
        except httpx.RequestError as exc:
            logger.warning("Geoapify network error path=%s", path)
            raise GeoapifyUnavailable("network") from exc

        status_code = response.status_code
        if status_code in (401, 403):
            logger.error("Geoapify key rejected path=%s status=%s", path, status_code)
            raise GeoapifyUnavailable("auth")
        if status_code == 429:
            logger.warning("Geoapify rate limited path=%s status=%s", path, status_code)
            raise GeoapifyUnavailable("rate_limited")
        if status_code >= 400:
            logger.warning("Geoapify upstream error path=%s status=%s", path, status_code)
            raise GeoapifyUnavailable("upstream")

        try:
            payload = response.json()
        except ValueError as exc:
            logger.warning("Geoapify invalid JSON path=%s", path)
            raise GeoapifyUnavailable("upstream") from exc

        if not isinstance(payload, dict):
            raise GeoapifyUnavailable("upstream")
        return payload

    async def geocode_city(self, name: str) -> CityOut | None:
        """Resolve a city name to coordinates and a Geoapify place_id."""
        cleaned_name = name.strip()
        cache_key = cleaned_name.lower()
        cached = await self.geocode_cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._get(
            "/v1/geocode/search",
            {
                "text": cleaned_name,
                "type": "city",
                "format": "json",
                "limit": 1,
                "bias": "countrycode:in",
            },
        )
        results = data.get("results")
        if not isinstance(results, list) or not results:
            return None

        first = results[0]
        if not isinstance(first, dict):
            return None

        rank = first.get("rank")
        if isinstance(rank, dict) and "confidence" in rank:
            try:
                if float(rank["confidence"]) < 0.5:
                    return None
            except (TypeError, ValueError):
                pass

        place_id = _truncate(first.get("place_id"), 600)
        lat = first.get("lat")
        lon = first.get("lon")
        if not place_id or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            return None

        city_name = (
            _truncate(first.get("city"), 200)
            or _truncate(first.get("name"), 200)
            or _truncate(cleaned_name, 200)
        )
        formatted = _truncate(first.get("formatted"), 300) or city_name

        city_out = CityOut(
            name=city_name,
            formatted=formatted,
            lat=float(lat),
            lon=float(lon),
            place_id=place_id,
        )
        await self.geocode_cache.set(
            cache_key,
            city_out,
            ttl=self.settings.geocode_cache_ttl_seconds,
        )
        return city_out

    async def search_places(
        self,
        city_place_id: str,
        category: Category,
        limit: int,
        offset: int,
    ) -> tuple[list[PlaceOut], bool]:
        """Search places inside a city boundary for a Travio category."""
        cache_key = ("search", city_place_id, category.value, limit, offset)
        cached = await self.places_cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._get(
            "/v2/places",
            {
                "categories": CATEGORY_MAP[category],
                "filter": f"place:{city_place_id}",
                "limit": limit,
                "offset": offset,
                "lang": "en",
            },
        )
        raw_features = data.get("features")
        if not isinstance(raw_features, list):
            raw_features = []

        has_more = len(raw_features) == limit
        places: list[PlaceOut] = []

        for feature in raw_features:
            if not isinstance(feature, dict):
                continue
            props = feature.get("properties")
            if not isinstance(props, dict):
                continue

            place_id = _truncate(props.get("place_id"), 600)
            place_name = _truncate(props.get("name"), 200)
            coords = _extract_coords(feature, props)
            if not place_id or not place_name or coords is None:
                continue

            raw_cats = props.get("categories")
            categories = (
                [str(c)[:80] for c in raw_cats[:10] if isinstance(c, str)]
                if isinstance(raw_cats, list)
                else []
            )
            address = _truncate(props.get("address_line2"), 300) or _truncate(
                props.get("formatted"), 300
            )
            city = _truncate(props.get("city"), 120)

            places.append(
                PlaceOut(
                    id=place_id,
                    name=place_name,
                    category=category,
                    categories=categories,
                    lat=coords[0],
                    lon=coords[1],
                    address=address,
                    city=city,
                )
            )

        result = (places, has_more)
        await self.places_cache.set(
            cache_key,
            result,
            ttl=self.settings.places_cache_ttl_seconds,
        )
        return result

    async def place_details(self, place_id: str) -> PlaceDetailOut | None:
        """Fetch detailed information for one Geoapify place_id."""
        cache_key = ("details", place_id)
        cached = await self.places_cache.get(cache_key)
        if cached is not None:
            return cached

        data = await self._get(
            "/v2/place-details",
            {
                "id": place_id,
                "features": "details",
                "lang": "en",
            },
        )
        features = data.get("features")
        if not isinstance(features, list) or not features:
            return None

        chosen = None
        for feature in features:
            if not isinstance(feature, dict):
                continue
            props = feature.get("properties")
            if isinstance(props, dict) and props.get("feature_type") == "details":
                chosen = feature
                break
        if chosen is None:
            chosen = features[0] if isinstance(features[0], dict) else None
        if chosen is None:
            return None

        props = chosen.get("properties")
        if not isinstance(props, dict):
            return None

        resolved_id = _truncate(props.get("place_id"), 600) or place_id
        name = (
            _truncate(props.get("name"), 200)
            or _truncate(props.get("address_line1"), 200)
            or _truncate(props.get("formatted"), 200)
        )
        coords = _extract_coords(chosen, props)
        if not name or coords is None:
            return None

        raw_cats = props.get("categories")
        categories = (
            [str(c)[:80] for c in raw_cats[:10] if isinstance(c, str)]
            if isinstance(raw_cats, list)
            else []
        )

        contact = props.get("contact") if isinstance(props.get("contact"), dict) else {}
        datasource = (
            props.get("datasource")
            if isinstance(props.get("datasource"), dict)
            else {}
        )
        raw_ds = (
            datasource.get("raw") if isinstance(datasource.get("raw"), dict) else {}
        )
        wiki_media = (
            props.get("wiki_and_media")
            if isinstance(props.get("wiki_and_media"), dict)
            else {}
        )
        facilities = (
            props.get("facilities")
            if isinstance(props.get("facilities"), dict)
            else {}
        )

        website = _safe_http_url(props.get("website")) or _safe_http_url(
            raw_ds.get("website")
        )
        phone = _truncate(contact.get("phone"), 80) or _truncate(raw_ds.get("phone"), 80)
        opening_hours = _truncate(props.get("opening_hours"), 300) or _truncate(
            raw_ds.get("opening_hours"), 300
        )
        description = _truncate(props.get("description"), 1000) or _truncate(
            raw_ds.get("description"), 1000
        )
        wikipedia = _format_wikipedia(wiki_media.get("wikipedia")) or _format_wikipedia(
            raw_ds.get("wikipedia")
        )
        wheelchair = _format_facility(facilities.get("wheelchair")) or _format_facility(
            props.get("wheelchair")
        )
        internet_access = _format_facility(
            facilities.get("internet_access")
        ) or _format_facility(props.get("internet_access"))

        detail = PlaceDetailOut(
            id=resolved_id,
            name=name,
            category=_infer_category(categories),
            categories=categories,
            lat=coords[0],
            lon=coords[1],
            address=_truncate(props.get("address_line2"), 300)
            or _truncate(props.get("formatted"), 300),
            city=_truncate(props.get("city"), 120),
            website=website,
            phone=phone,
            opening_hours=opening_hours,
            description=description,
            wikipedia=wikipedia,
            wheelchair=wheelchair,
            internet_access=internet_access,
        )
        await self.places_cache.set(
            cache_key,
            detail,
            ttl=self.settings.places_cache_ttl_seconds,
        )
        return detail
