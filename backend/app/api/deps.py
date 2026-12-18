from datetime import date, datetime, timedelta, timezone
import logging
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    AuthConfigError,
    AuthError,
    AuthUnavailableError,
    verify_access_token,
)
from app.db.session import SessionLocal, get_db
from app.models.profile import Profile
from app.services.cache import TTLCache
from app.services.duffel import DuffelClient, DuffelLiveTokenRefused
from app.services.fx import FxClient
from app.services.geoapify import GeoapifyClient
from app.services.osrm import OsrmClient
from app.services.planning.factory import get_planner
from app.services.planning.runner import PlanRunner
from app.services.rate_limit import SlidingWindowLimiter

logger = logging.getLogger(__name__)
bearer = HTTPBearer(auto_error=False)

_geocode_cache = TTLCache(maxsize=500, ttl=86400)
_places_cache = TTLCache(maxsize=500, ttl=900)
_osrm_cache = TTLCache(maxsize=500, ttl=86400)
_flight_search_cache = TTLCache(maxsize=200, ttl=600)
_fx_fresh_cache = TTLCache(maxsize=50, ttl=43200)
_fx_stale_cache = TTLCache(maxsize=50, ttl=7 * 86400)
_places_limiter = SlidingWindowLimiter(limit_per_minute=30)
_plan_generate_limiter = SlidingWindowLimiter(limit_per_minute=5)
_flight_search_limiter = SlidingWindowLimiter(limit_per_minute=15)
_invite_limiter = SlidingWindowLimiter(limit_per_minute=20)
_comment_limiter = SlidingWindowLimiter(limit_per_minute=10)
_vote_limiter = SlidingWindowLimiter(limit_per_minute=60)
_share_limiter = SlidingWindowLimiter(limit_per_minute=60)


def _mask_email(email: str | None) -> str:
    """Mask an email address for safe logging."""
    if not email or "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    prefix = local[0] if local else "*"
    return f"{prefix}***@{domain}"


async def get_current_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    """Validate the Bearer JWT from the Authorization header and return claims."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        logger.info("Auth rejected: missing or invalid bearer header")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return verify_access_token(credentials.credentials)
    except AuthConfigError as exc:
        logger.warning("Auth rejected: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Auth not configured",
        ) from exc
    except AuthUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Auth temporarily unavailable",
        ) from exc
    except AuthError as exc:
        logger.info("Auth rejected: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def get_current_profile(
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> Profile:
    """Load the authenticated user's Profile, creating it on first request."""
    try:
        user_id = uuid.UUID(str(claims["sub"]))
    except (KeyError, ValueError, TypeError) as exc:
        logger.info("Auth rejected: invalid sub claim")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    token_email = claims.get("email")
    result = await db.execute(select(Profile).where(Profile.id == user_id))
    profile = result.scalar_one_or_none()

    if profile is None:
        if not token_email or not isinstance(token_email, str):
            logger.info("Auth rejected: missing email claim for new profile")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not authenticated",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user_meta = claims.get("user_metadata")
        meta = user_meta if isinstance(user_meta, dict) else {}
        raw_name = meta.get("full_name") or meta.get("name")
        display_name = raw_name.strip()[:100] if isinstance(raw_name, str) and raw_name.strip() else None
        raw_avatar = meta.get("avatar_url")
        avatar_url = raw_avatar.strip() if isinstance(raw_avatar, str) and raw_avatar.strip() else None

        profile = Profile(
            id=user_id,
            email=token_email,
            display_name=display_name,
            avatar_url=avatar_url,
        )
        db.add(profile)
        try:
            await db.commit()
            await db.refresh(profile)
            logger.info("Created profile for %s", _mask_email(profile.email))
        except IntegrityError:
            await db.rollback()
            retry = await db.execute(select(Profile).where(Profile.id == user_id))
            profile = retry.scalar_one_or_none()
            if profile is None:
                raise
        return profile

    if isinstance(token_email, str) and token_email and profile.email != token_email:
        profile.email = token_email
        await db.commit()
        await db.refresh(profile)

    return profile


def get_places_limiter() -> SlidingWindowLimiter:
    """Return the shared per-user rate limiter for place searches."""
    return _places_limiter


def get_geoapify_client(request: Request) -> GeoapifyClient:
    """Build a GeoapifyClient backed by the shared lifespan httpx.AsyncClient."""
    settings = get_settings()
    http_client = getattr(request.app.state, "geoapify_http_client", None)
    if http_client is None:
        http_client = httpx.AsyncClient(
            base_url=settings.geoapify_base_url,
            timeout=settings.geoapify_timeout_seconds,
            headers={"Accept": "application/json"},
        )
        request.app.state.geoapify_http_client = http_client

    return GeoapifyClient(
        http_client=http_client,
        settings=settings,
        geocode_cache=_geocode_cache,
        places_cache=_places_cache,
    )


def get_osrm_client(request: Request) -> OsrmClient:
    """Build an OsrmClient backed by the shared outbound httpx.AsyncClient."""
    settings = get_settings()
    http_client = getattr(request.app.state, "outbound_http_client", None)
    if http_client is None:
        http_client = httpx.AsyncClient(
            timeout=8.0,
            headers={"User-Agent": settings.outbound_user_agent},
        )
        request.app.state.outbound_http_client = http_client

    return OsrmClient(
        http_client=http_client,
        settings=settings,
        cache=_osrm_cache,
    )


def get_plan_generate_limiter() -> SlidingWindowLimiter:
    """Return the shared per-user rate limiter for plan generation."""
    return _plan_generate_limiter


def get_today_date() -> date:
    """Return today's calendar date in settings.app_timezone."""
    tz_name = get_settings().app_timezone
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz = timezone(timedelta(hours=5, minutes=30)) if tz_name == "Asia/Kolkata" else timezone.utc
    return datetime.now(tz).date()


def get_plan_runner(request: Request) -> PlanRunner:
    """Return the shared background PlanRunner attached to app.state."""
    runner = getattr(request.app.state, "plan_runner", None)
    if runner is None:
        settings = get_settings()
        geo_http = getattr(request.app.state, "geoapify_http_client", None)
        if geo_http is None:
            geo_http = httpx.AsyncClient(
                base_url=settings.geoapify_base_url,
                timeout=settings.geoapify_timeout_seconds,
                headers={"Accept": "application/json"},
            )
            request.app.state.geoapify_http_client = geo_http
        out_http = getattr(request.app.state, "outbound_http_client", None)
        if out_http is None:
            out_http = httpx.AsyncClient(
                timeout=8.0,
                headers={"User-Agent": settings.outbound_user_agent},
            )
            request.app.state.outbound_http_client = out_http
        runner = PlanRunner(
            SessionLocal,
            lambda s: get_planner(
                s,
                geoapify_http_client=geo_http,
                outbound_http_client=out_http,
                geocode_cache=_geocode_cache,
                places_cache=_places_cache,
                osrm_cache=_osrm_cache,
            ),
            settings,
        )
        request.app.state.plan_runner = runner
    return runner


def get_flight_search_limiter() -> SlidingWindowLimiter:
    """Return the shared per-user rate limiter for flight searches."""
    return _flight_search_limiter


def get_invite_limiter() -> SlidingWindowLimiter:
    """Return the shared per-user rate limiter for invite preview and accept."""
    return _invite_limiter


def get_comment_limiter() -> SlidingWindowLimiter:
    """Return the shared per-user rate limiter for posting comments."""
    return _comment_limiter


def get_vote_limiter() -> SlidingWindowLimiter:
    """Return the shared per-user rate limiter for stop votes."""
    return _vote_limiter


def get_share_limiter() -> SlidingWindowLimiter:
    """Return the shared per-IP rate limiter for public share lookups."""
    return _share_limiter


def get_duffel_client(request: Request) -> DuffelClient:
    """Build a DuffelClient backed by the shared lifespan httpx.AsyncClient."""
    settings = get_settings()
    http_client = getattr(request.app.state, "duffel_http_client", None)
    if http_client is None:
        http_client = httpx.AsyncClient(
            base_url=settings.duffel_base_url,
            timeout=settings.duffel_timeout_seconds,
            headers={
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "Duffel-Version": settings.duffel_version,
            },
        )
        request.app.state.duffel_http_client = http_client

    try:
        return DuffelClient(
            http_client=http_client,
            settings=settings,
            search_cache=_flight_search_cache,
        )
    except DuffelLiveTokenRefused as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live Duffel API tokens are disabled in test mode",
        ) from exc


def get_fx_client(request: Request) -> FxClient:
    """Build an FxClient backed by the shared lifespan httpx.AsyncClient."""
    settings = get_settings()
    http_client = getattr(request.app.state, "fx_http_client", None)
    if http_client is None:
        http_client = httpx.AsyncClient(
            base_url=settings.fx_base_url,
            timeout=settings.fx_timeout_seconds,
            headers={"Accept": "application/json"},
        )
        request.app.state.fx_http_client = http_client
    return FxClient(
        http_client=http_client,
        settings=settings,
        fresh_cache=_fx_fresh_cache,
        stale_cache=_fx_stale_cache,
    )
