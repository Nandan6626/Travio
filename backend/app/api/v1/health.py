from fastapi import APIRouter

from app.core.config import get_settings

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
