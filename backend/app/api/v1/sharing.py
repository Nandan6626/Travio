from typing import Annotated
import uuid
from fastapi import APIRouter, Depends, Path, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_profile, get_share_limiter
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import request_id_ctx
from app.db.session import get_db
from app.models.profile import Profile
from app.schemas.sharing import PublicTripOut, SharingOut, SharingUpdateIn
from app.services.rate_limit import SlidingWindowLimiter
from app.services.sharing import (
    get_public_trip_by_token,
    get_sharing,
    is_valid_share_token,
    reset_share_link,
    update_sharing,
)

router = APIRouter(tags=["sharing"])

_PUBLIC_SHARE_HEADERS = {
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def _share_error_response(
    request: Request,
    status_code: int,
    code: str,
    detail: str,
) -> JSONResponse:
    req_id = getattr(request.state, "request_id", None) or request_id_ctx.get("-")
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "code": code},
        headers={**_PUBLIC_SHARE_HEADERS, "X-Request-ID": req_id},
    )


@router.get("/trips/{trip_id}/sharing", response_model=SharingOut)
async def get_trip_sharing(
    response: Response,
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SharingOut:
    """Return sharing status for any trip member."""
    response.headers["Cache-Control"] = "no-store"
    return await get_sharing(db, trip_id, profile.id)


@router.put("/trips/{trip_id}/sharing", response_model=SharingOut)
async def put_trip_sharing(
    trip_id: Annotated[uuid.UUID, Path()],
    body: SharingUpdateIn,
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SharingOut:
    """Enable/disable public sharing or toggle budget visibility (OWNER only)."""
    return await update_sharing(db, trip_id, profile.id, body)


@router.post("/trips/{trip_id}/sharing/reset", response_model=SharingOut)
async def post_reset_trip_sharing(
    trip_id: Annotated[uuid.UUID, Path()],
    profile: Profile = Depends(get_current_profile),
    db: AsyncSession = Depends(get_db),
) -> SharingOut:
    """Generate a fresh public share token (OWNER only)."""
    return await reset_share_link(db, trip_id, profile.id)


@router.get("/share/{token}", response_model=PublicTripOut)
async def get_public_share(
    token: Annotated[str, Path()],
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    limiter: SlidingWindowLimiter = Depends(get_share_limiter),
) -> PublicTripOut | JSONResponse:
    """Return a cut-down, read-only public view of a shared trip (no login)."""
    settings = get_settings()
    # TODO (W29): extract client IP from trusted proxy headers once reverse proxy is configured.
    client_ip = request.client.host if request.client and request.client.host else "unknown"
    allowed, _retry_after = await limiter.check(
        client_ip,
        limit=settings.share_rate_limit_per_minute,
    )
    if not allowed:
        return _share_error_response(
            request,
            status.HTTP_429_TOO_MANY_REQUESTS,
            "rate_limited",
            "Too many requests. Please wait a moment and try again.",
        )

    if not is_valid_share_token(token):
        return _share_error_response(
            request,
            status.HTTP_404_NOT_FOUND,
            "share_not_found",
            "This share link is not valid or has been turned off.",
        )

    for header, val in _PUBLIC_SHARE_HEADERS.items():
        response.headers[header] = val

    try:
        return await get_public_trip_by_token(db, token)
    except AppError as exc:
        return _share_error_response(
            request,
            exc.status_code,
            exc.code,
            str(exc.detail),
        )
