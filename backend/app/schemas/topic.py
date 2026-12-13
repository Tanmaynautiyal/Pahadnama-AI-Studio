"""Topic schemas."""
from pydantic import Field

from app.models.enums import TopicStatus
from app.schemas.base import ORMBase, TimestampedSchema


class TopicCreate(ORMBase):
    title: str = Field(min_length=1, max_length=500)
    description: str | None = None
    status: TopicStatus = TopicStatus.IDEA


class TopicUpdate(ORMBase):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = None
    status: TopicStatus | None = None


class TopicRead(TimestampedSchema):
    id: int
    title: str
    description: str | None
    status: TopicStatus
    created_by_id: int | None
