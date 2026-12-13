"""Consistent API response envelope helpers.

Every successful endpoint returns: {success: true, data: ..., [meta: ...]}
Errors use the matching envelope from app.core.exceptions.
"""
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class ResponseMeta(BaseModel):
    """Placeholder for future request-scoped metadata (request_id, etc.)."""


class Envelope(BaseModel, Generic[T]):
    success: bool = True
    data: T
    meta: ResponseMeta | None = None


class PaginatedEnvelope(BaseModel, Generic[T]):
    success: bool = True
    data: list[T]
    meta: PaginationMeta


def paginated(
    items: list[Any], *, page: int, page_size: int, total_items: int
) -> dict[str, Any]:
    """Build a paginated success envelope."""
    total_pages = (total_items + page_size - 1) // page_size if page_size else 0
    return {
        "success": True,
        "data": items,
        "meta": {
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
        },
    }
