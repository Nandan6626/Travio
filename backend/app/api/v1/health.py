import logging
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Return service health status and metadata."""
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": "0.1.0",
    }


@router.get("/health/db", tags=["health"])
async def health_check_db(db: AsyncSession = Depends(get_db)):
    """Verify database connectivity without exposing internal details."""
    try:
        await db.execute(text("SELECT 1"))
        return {"database": "ok"}
    except Exception:
        logger.exception("Database health check failed")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"database": "unavailable"},
        )
