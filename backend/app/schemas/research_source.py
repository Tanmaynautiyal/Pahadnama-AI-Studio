"""ResearchSource schemas."""
from datetime import date

from pydantic import Field, HttpUrl

from app.models.enums import SourceStatus
from app.schemas.base import ORMBase, TimestampedSchema


class ResearchSourceCreate(ORMBase):
    topic_id: int
    url: HttpUrl | None = None
    title: str | None = Field(default=None, max_length=500)
    content: str | None = None
    status: SourceStatus = SourceStatus.PENDING


class ResearchSourceUpdate(ORMBase):
    url: HttpUrl | None = None
    title: str | None = Field(default=None, max_length=500)
    content: str | None = None
    status: SourceStatus | None = None


class ResearchSourceRead(TimestampedSchema):
    id: int
    topic_id: int
    url: str | None
    title: str | None
    content: str | None
    status: SourceStatus
    publication_date: date | None
    subject: str
    verification: str
    classification: str
    reviewer_id: int | None
