"""Generic router factory: builds CRUD route sets for any (schema, service) pair.

Keeps the nine resource routers DRY. Each generated router exposes:
  GET    ""          -> paginated list (with optional equality filters)
  POST   ""          -> create
  GET    /{id}       -> retrieve
  PATCH  /{id}       -> partial update
  DELETE /{id}       -> delete

NOTE: endpoint parameters must reference the *concrete* schema classes
(closure variables), not TypeVars — FastAPI cannot resolve TypeVar
annotations and would misroute bodies as query parameters.
"""
import inspect
from collections.abc import Sequence
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.responses import paginated
from app.utils.pagination import Pagination, parse_pagination


def _dump(schema: BaseModel) -> dict[str, Any]:
    values = schema.model_dump(exclude_unset=True)
    if values.get("url") is not None:
        values["url"] = str(values["url"])
    return values


def _filter_dependency(fields: tuple[str, ...]) -> Any:
    """Build a FastAPI dependency exposing optional equality filters."""
    params = [
        inspect.Parameter(
            field,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            default=Query(None),
            annotation=str | None,
        )
        for field in fields
    ]

    def dependency(**kwargs: Any) -> dict[str, Any]:
        return {k: v for k, v in kwargs.items() if v is not None}

    dependency.__signature__ = inspect.Signature(params)  # type: ignore[attr-defined]
    return dependency


def build_crud_router(
    *,
    prefix: str,
    tags: list[str],
    read_schema: type[BaseModel],
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    service_factory: Any,
    filter_fields: tuple[str, ...] = (),
    dependencies: Sequence[Any] = (),
    write_dependencies: Sequence[Any] = (),
    read_only: bool = False,
) -> APIRouter:
    """Create a CRUD APIRouter bound to one entity.

    service_factory: callable(session) -> CRUDService
    filter_fields: query params offered on the list endpoint (must be real
        columns, e.g. ("status",)).
    dependencies: router-level dependencies applied to every endpoint.
    write_dependencies: applied only to create/update/delete endpoints
        (e.g. role guards).
    """

    def get_service(session: AsyncSession = Depends(get_db)) -> Any:
        return service_factory(session)

    router = APIRouter(prefix=prefix, tags=tags, dependencies=list(dependencies))
    list_filters = _filter_dependency(filter_fields) if filter_fields else None

    async def _serialize(entity: Any) -> dict[str, Any]:
        return read_schema.model_validate(entity).model_dump(mode="json")

    if list_filters is not None:

        @router.get("")
        async def list_items(
            pagination: Pagination = Depends(parse_pagination),
            service: Any = Depends(get_service),
            filters: dict[str, Any] = Depends(list_filters),
        ) -> dict:
            result = await service.list_paginated(pagination, filters=filters)
            items = [await _serialize(i) for i in result["items"]]
            return paginated(
                items,
                page=pagination.page,
                page_size=pagination.page_size,
                total_items=result["meta"]["total_items"],
            )

    else:

        @router.get("")
        async def list_items_no_filter(
            pagination: Pagination = Depends(parse_pagination),
            service: Any = Depends(get_service),
        ) -> dict:
            result = await service.list_paginated(pagination)
            items = [await _serialize(i) for i in result["items"]]
            return paginated(
                items,
                page=pagination.page,
                page_size=pagination.page_size,
                total_items=result["meta"]["total_items"],
            )

    if read_only:
        return router

    @router.post(
        "",
        status_code=status.HTTP_201_CREATED,
        dependencies=list(write_dependencies),
    )
    async def create_item(
        payload: create_schema, service: Any = Depends(get_service)  # type: ignore[valid-type]
    ) -> dict:
        entity = await service.create(**_dump(payload))
        return {"success": True, "data": await _serialize(entity)}

    @router.get("/{item_id}")
    async def get_item(item_id: int, service: Any = Depends(get_service)) -> dict:
        entity = await service.get_or_404(item_id)
        return {"success": True, "data": await _serialize(entity)}

    @router.patch(
        "/{item_id}",
        dependencies=list(write_dependencies),
    )
    async def update_item(
        item_id: int,
        payload: update_schema,  # type: ignore[valid-type]
        service: Any = Depends(get_service),
    ) -> dict:
        entity = await service.update(item_id, **_dump(payload))
        return {"success": True, "data": await _serialize(entity)}

    @router.delete(
        "/{item_id}",
        dependencies=list(write_dependencies),
    )
    async def delete_item(item_id: int, service: Any = Depends(get_service)) -> dict:
        await service.delete(item_id)
        return {"success": True, "data": {"id": item_id, "deleted": True}}

    return router
