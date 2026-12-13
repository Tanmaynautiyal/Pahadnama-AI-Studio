"""Health check business logic."""
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class HealthService:
    def __init__(self, session: AsyncSession | None = None) -> None:
        self._session = session

    async def database_ok(self) -> tuple[bool, str]:
        """Returns (ok, detail). Never raises."""
        if self._session is None:
            return False, "database session unavailable"
        try:
            result = await self._session.execute(text("SELECT 1"))
            result.scalar_one()
            return True, "connected"
        except Exception as exc:  # noqa: BLE001 - health check must not raise
            logger.warning("Database health check failed: %s", type(exc).__name__)
            return False, "unavailable"
