"""Generic async repository: all CRUD logic lives here, once.

Concrete repositories add only entity-specific queries.
"""
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Data access for one model. Services compose repositories; they never
    write queries themselves."""

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, entity_id: int) -> ModelT | None:
        return await self.session.get(self.model, entity_id)

    async def list(
        self,
        *,
        offset: int = 0,
        limit: int = 20,
        filters: dict[str, Any] | None = None,
        order_by: Any = None,
    ) -> tuple[list[ModelT], int]:
        """Return (items, total_count) with optional equality filters."""
        stmt: Select = select(self.model)
        count_stmt = select(func.count()).select_from(self.model)
        for field, value in (filters or {}).items():
            if value is None:
                continue
            condition = getattr(self.model, field) == value
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        stmt = stmt.offset(offset).limit(limit)
        stmt = stmt.order_by(order_by or self.model.id)  # type: ignore[attr-defined]

        items = list((await self.session.execute(stmt)).scalars().all())
        total = (await self.session.execute(count_stmt)).scalar_one()
        return items, total

    async def create(self, **data: Any) -> ModelT:
        entity = self.model(**data)
        self.session.add(entity)
        await self.session.flush()
        await self.session.refresh(entity)
        return entity

    async def update(self, entity: ModelT, **data: Any) -> ModelT:
        for key, value in data.items():
            if value is not None:
                setattr(entity, key, value)
        await self.session.flush()
        await self.session.refresh(entity)
        return entity

    async def delete(self, entity: ModelT) -> None:
        await self.session.delete(entity)
        await self.session.flush()

    async def commit(self) -> None:
        await self.session.commit()
