"""Analytics API routes: real social media insights, comparisons, and recommendations."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.dependencies import DB, CurrentUser, Editor, ok
from app.core.exceptions import ValidationAppError
from app.services import analytics as svc

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _resolve_range(
    date_from: date | None, date_to: date | None, days: int
) -> tuple[date, date]:
    today = datetime.now(UTC).date()
    end = date_to or today
    start = date_from or (end - timedelta(days=days - 1))
    if start > end:
        raise ValidationAppError("Start date must be on or before end date.")
    if (end - start).days > 366:
        raise ValidationAppError("Date range cannot exceed 366 days.")
    return start, end


@router.get("/overview")
async def overview(
    user: CurrentUser,
    db: DB,
    days: Annotated[int, Query(ge=1, le=366)] = 30,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    platform: Annotated[Literal["facebook", "instagram", "youtube", "x"] | None, Query()] = None,
    refresh: Annotated[bool, Query()] = False,
) -> dict:
    """Return cached or freshly-synced social media analytics and production totals."""
    start, end = _resolve_range(date_from, date_to, days)
    data = await svc.get_analytics_overview(
        db,
        user.id,
        date_from=start,
        date_to=end,
        platform=platform,
        refresh=refresh,
    )
    return ok(data)


@router.post("/recommendations")
async def recommendations(
    user: Editor,
    db: DB,
    days: Annotated[int, Query(ge=1, le=366)] = 30,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    platform: Annotated[Literal["facebook", "instagram", "youtube", "x"] | None, Query()] = None,
) -> dict:
    """Generate AI content recommendations strictly from real synced metrics."""
    start, end = _resolve_range(date_from, date_to, days)
    data = await svc.generate_recommendations(
        db,
        user.id,
        date_from=start,
        date_to=end,
        platform=platform,
    )
    return ok(data)
