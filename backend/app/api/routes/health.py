"""Health check routes (public — no DB dependency at bootstrap time)."""
from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Liveness probe: the API process is up."""
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}
