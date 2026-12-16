import os
import uuid
import httpx
import pytest

from app.core.config import get_settings
from app.schemas.itinerary import validate_itinerary
from app.services.cache import TTLCache
from app.services.geoapify import GeoapifyClient
from app.services.llm import LlmClient
from app.services.osrm import OsrmClient
from app.services.planning.ai.planner import AiPlanner
from app.services.planning.base import PlanRequest, Ready
from app.services.weather import OpenMeteoClient


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_AI_TESTS") != "1",
    reason="Set RUN_LIVE_AI_TESTS=1 to run the live OpenAI + Geoapify test",
)
async def test_ai_planner_live_mysuru(caplog):
    settings = get_settings()
    assert settings.openai_api_key.strip(), "OPENAI_API_KEY must be set in backend/.env"
    assert settings.geoapify_api_key.strip(), "GEOAPIFY_API_KEY must be set in backend/.env"

    async with (
        httpx.AsyncClient(
            base_url=settings.geoapify_base_url,
            timeout=settings.geoapify_timeout_seconds,
            headers={"Accept": "application/json"},
        ) as geo_http,
        httpx.AsyncClient(
            timeout=8.0,
            headers={"User-Agent": settings.outbound_user_agent},
        ) as out_http,
    ):
        created_llms: list[LlmClient] = []

        def _llm_factory(cfg):
            client = LlmClient(cfg)
            created_llms.append(client)
            return client

        planner = AiPlanner(
            settings=settings,
            geoapify_client=GeoapifyClient(
                http_client=geo_http,
                settings=settings,
                geocode_cache=TTLCache(maxsize=50, ttl=300),
                places_cache=TTLCache(maxsize=50, ttl=300),
            ),
            osrm_client=OsrmClient(http_client=out_http, settings=settings),
            weather_client=OpenMeteoClient(http_client=out_http, settings=settings),
            llm_factory=_llm_factory,
        )

        async def report(step: str, progress: int) -> None:
            print(f"[progress] {step} ({progress}%)")

        result = await planner.plan(
            PlanRequest(
                session_id=uuid.uuid4(),
                user_id=uuid.uuid4(),
                prompt="2 days in Mysuru for 2 people",
            ),
            report,
        )
        assert isinstance(result, Ready)
        validate_itinerary(result.itinerary)
        llm = created_llms[-1]
        print(
            f"Live Mysuru ready: {result.itinerary.title} | "
            f"calls={llm.call_count} in={llm.total_input_tokens} out={llm.total_output_tokens}"
        )
