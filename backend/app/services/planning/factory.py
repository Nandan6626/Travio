from collections.abc import Callable
from datetime import date
import httpx

from app.core.config import Settings
from app.services.cache import TTLCache
from app.services.geoapify import GeoapifyClient
from app.services.llm import LlmClientProtocol
from app.services.osrm import OsrmClient
from app.services.planning.ai.planner import AiPlanner
from app.services.planning.base import Planner, PlannerError
from app.services.planning.fake import FakePlanner
from app.services.weather import OpenMeteoClient

_fallback_geocode_cache = TTLCache(maxsize=500, ttl=86400)
_fallback_places_cache = TTLCache(maxsize=500, ttl=900)
_fallback_osrm_cache = TTLCache(maxsize=500, ttl=86400)


def is_ai_planner_configured(settings: Settings) -> bool:
    """Return True when both OpenAI and Geoapify keys are non-empty."""
    return bool(settings.openai_api_key.strip() and settings.geoapify_api_key.strip())


def get_planner(
    settings: Settings,
    *,
    geoapify_http_client: httpx.AsyncClient | None = None,
    outbound_http_client: httpx.AsyncClient | None = None,
    geocode_cache: TTLCache | None = None,
    places_cache: TTLCache | None = None,
    osrm_cache: TTLCache | None = None,
    llm_factory: Callable[[Settings], LlmClientProtocol] | None = None,
    clock: Callable[[], date] = date.today,
) -> Planner:
    """Instantiate the configured Planner implementation without silent fallback."""
    backend = settings.planner_backend.strip().lower()
    if backend == "fake":
        return FakePlanner(step_delay_seconds=settings.fake_planner_step_delay_seconds)

    if backend == "ai":
        if not is_ai_planner_configured(settings):
            raise PlannerError("ai_unavailable", "The AI planner is not set up")

        geo_http = geoapify_http_client or httpx.AsyncClient(
            base_url=settings.geoapify_base_url,
            timeout=settings.geoapify_timeout_seconds,
            headers={"Accept": "application/json"},
        )
        out_http = outbound_http_client or httpx.AsyncClient(
            timeout=8.0,
            headers={"User-Agent": settings.outbound_user_agent},
        )
        geo_client = GeoapifyClient(
            http_client=geo_http,
            settings=settings,
            geocode_cache=geocode_cache or _fallback_geocode_cache,
            places_cache=places_cache or _fallback_places_cache,
        )
        osrm_client = OsrmClient(
            http_client=out_http,
            settings=settings,
            cache=osrm_cache or _fallback_osrm_cache,
        )
        weather_client = OpenMeteoClient(
            http_client=out_http,
            settings=settings,
            clock=clock,
        )
        return AiPlanner(
            settings=settings,
            geoapify_client=geo_client,
            osrm_client=osrm_client,
            weather_client=weather_client,
            llm_factory=llm_factory,
            clock=clock,
        )

    raise ValueError(f"Unsupported planner_backend: {settings.planner_backend}")
