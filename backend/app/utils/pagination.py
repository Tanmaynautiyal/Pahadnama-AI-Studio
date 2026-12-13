"""Pagination parsing shared by all list endpoints."""
import math
from dataclasses import dataclass

from fastapi import Query

from app.core.config import settings


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination_meta(pagination: Pagination, total_items: int) -> dict:
    """Compute pagination metadata for an envelope."""
    return {
        "page": pagination.page,
        "page_size": pagination.page_size,
        "total_items": total_items,
        "total_pages": math.ceil(total_items / pagination.page_size)
        if pagination.page_size
        else 0,
    }


def parse_pagination(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(
        settings.PAGE_SIZE_DEFAULT, ge=1, le=settings.PAGE_SIZE_MAX
    ),
) -> Pagination:
    """FastAPI dependency producing a validated Pagination object."""
    return Pagination(page=page, page_size=page_size)
