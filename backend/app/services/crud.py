"""Generic CRUD service: business-agnostic create/list/get/update/delete.

Route modules compose this with a repository; entity-specific rules go in
subclasses. No HTTP concerns here.
"""

from typing import Any, Generic, TypeVar

from app.core.exceptions import ConflictError, NotFoundError
from app.repositories.base import BaseRepository
from app.utils.pagination import Pagination, pagination_meta

ModelT = TypeVar("ModelT")


class CRUDService(Generic[ModelT]):
    def __init__(self, repository: BaseRepository[ModelT]) -> None:
        self.repo = repository

    async def list_paginated(
        self, pagination: Pagination, *, filters: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        items, total = await self.repo.list(
            offset=pagination.offset, limit=pagination.page_size, filters=filters
        )
        return {"items": items, "meta": pagination_meta(pagination, total)}

    async def get_or_404(self, entity_id: int) -> ModelT:
        entity = await self.repo.get(entity_id)
        if entity is None:
            raise NotFoundError(f"{self.repo.model.__name__} {entity_id} not found")
        return entity

    async def create(self, **data: Any) -> ModelT:
        if self.repo.model.__tablename__ == "topics":
            from app.services.editorial import unique_topic

            await unique_topic(self.repo.session, data["title"])
        if self.repo.model.__tablename__ == "videos":
            raise ConflictError("Create renders through Video Generator.")
        entity = await self.repo.create(**data)
        await self.repo.commit()
        return entity

    async def update(self, entity_id: int, **data: Any) -> ModelT:
        entity = await self.get_or_404(entity_id)
        if self.repo.model.__tablename__ == "topics" and data.get("title") is not None:
            from app.services.editorial import unique_topic

            await unique_topic(self.repo.session, data["title"], entity_id)
        if self.repo.model.__tablename__ == "research_sources":
            entity.verification = "pending"
            entity.reviewer_id = None
            entity.classification = "uncertain"
            if data.get("url") and data["url"] != entity.url:
                entity.publication_date = None
        if self.repo.model.__tablename__ == "videos":
            raise ConflictError("Use video queue controls.")
        if self.repo.model.__tablename__ == "scheduled_posts" and data.get("status"):
            from app.services.production import publish_check

            if data["status"].value not in ("draft", "scheduled"):
                raise ConflictError(
                    "Only the publishing integration can set delivery status."
                )
            if data["status"].value == "scheduled":
                await publish_check(self.repo.session, entity.video_id)
        entity = await self.repo.update(entity, **data)
        await self.repo.commit()
        return entity

    async def delete(self, entity_id: int) -> None:
        entity = await self.get_or_404(entity_id)
        from sqlalchemy import select

        from app.models.automation import Delivery
        from app.models.scheduled_post import ScheduledPost
        from app.models.video import Video
        from app.services.production import remove_output
        from app.services.render import asset_path

        if isinstance(entity,Video) and await self.repo.session.scalar(select(Delivery.id).join(ScheduledPost).where(ScheduledPost.video_id==entity.id)):
            raise ConflictError("Videos in delivery history are retained for duplicate prevention.")
        path = None
        if self.repo.model.__tablename__ == "media_assets" and entity.provenance:
            specs = await self.repo.session.scalars(
                select(Video.render_spec).where(Video.render_spec.is_not(None))
            )
            if any(str(entity.id) in s["credits"] for s in specs if s):
                raise ConflictError("This file is referenced by a render.")
            path = asset_path(entity.file_path)
        if (
            self.repo.model.__tablename__ == "videos"
            and entity.status.value in ("queued", "rendering")
            and entity.render_spec
        ):
            raise ConflictError("Cancel this job before removing it.")
        await self.repo.delete(entity)
        await self.repo.commit()
        if path:
            path.unlink(missing_ok=True)
        if isinstance(entity, Video) and entity.render_spec:
            remove_output(entity.output_path)
