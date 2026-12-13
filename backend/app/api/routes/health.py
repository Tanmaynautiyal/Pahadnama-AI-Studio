"""Health check routes: liveness, readiness, database connectivity."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.services.health import HealthService

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    """Liveness probe: the API process is up (no DB dependency)."""
    return {"success": True, "data": {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV, "registration": settings.ALLOW_REGISTRATION}}


@router.get("/health/ready")
async def readiness_check(session: AsyncSession = Depends(get_db)) -> dict:
    """Readiness probe: verifies database connectivity."""
    ok, detail = await HealthService(session).database_ok()
    return {
        "success": ok,
        "data": {"status": "ok" if ok else "degraded", "database": detail},
    }
