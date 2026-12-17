from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import httpx

from app.api.deps import _geocode_cache, _osrm_cache, _places_cache
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.request_id import RequestIdMiddleware
from app.db.session import SessionLocal, engine
from app.services.planning.factory import get_planner, is_ai_planner_configured
from app.services.planning.runner import PlanRunner

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage shared HTTP clients, planning runner, and DB disposal."""
    current_settings = get_settings()
    if (
        current_settings.planner_backend.strip().lower() == "ai"
        and not is_ai_planner_configured(current_settings)
    ):
        logger.error(
            "PLANNER_BACKEND=ai requires both OPENAI_API_KEY and GEOAPIFY_API_KEY; /plan/generate will return 503."
        )

    duffel_key = current_settings.duffel_api_key.strip()
    if (
        duffel_key
        and not duffel_key.startswith("duffel_test_")
        and not current_settings.duffel_allow_live
    ):
        logger.error(
            "Refusing non-test DUFFEL_API_KEY while DUFFEL_ALLOW_LIVE is false; flight search endpoints will return 503."
        )

    app.state.geoapify_http_client = httpx.AsyncClient(
        base_url=current_settings.geoapify_base_url,
        timeout=current_settings.geoapify_timeout_seconds,
        headers={"Accept": "application/json"},
    )
    app.state.outbound_http_client = httpx.AsyncClient(
        timeout=8.0,
        headers={"User-Agent": current_settings.outbound_user_agent},
    )
    app.state.duffel_http_client = httpx.AsyncClient(
        base_url=current_settings.duffel_base_url,
        timeout=current_settings.duffel_timeout_seconds,
        headers={
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "Duffel-Version": current_settings.duffel_version,
        },
    )
    app.state.fx_http_client = httpx.AsyncClient(
        base_url=current_settings.fx_base_url,
        timeout=current_settings.fx_timeout_seconds,
        headers={"Accept": "application/json"},
    )
    app.state.plan_runner = PlanRunner(
        SessionLocal,
        lambda s: get_planner(
            s,
            geoapify_http_client=app.state.geoapify_http_client,
            outbound_http_client=app.state.outbound_http_client,
            geocode_cache=_geocode_cache,
            places_cache=_places_cache,
            osrm_cache=_osrm_cache,
        ),
        current_settings,
    )
    await app.state.plan_runner.recover_stale()
    try:
        yield
    finally:
        await app.state.plan_runner.shutdown()
        await app.state.fx_http_client.aclose()
        await app.state.duffel_http_client.aclose()
        await app.state.outbound_http_client.aclose()
        await app.state.geoapify_http_client.aclose()
        await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestIdMiddleware)

app.include_router(api_router)
