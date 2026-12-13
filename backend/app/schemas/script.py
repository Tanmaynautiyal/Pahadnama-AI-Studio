"""Script schemas."""
from pydantic import Field

from app.models.enums import ScriptStatus
from app.schemas.base import ORMBase, TimestampedSchema


class ScriptCreate(ORMBase):
    topic_id: int
    title: str = Field(min_length=1, max_length=500)
    body: str = ""
    status: ScriptStatus = ScriptStatus.DRAFT


class ScriptUpdate(ORMBase):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    body: str | None = None
    status: ScriptStatus | None = None


class ScriptRead(TimestampedSchema):
    id: int
    topic_id: int
    title: str
    body: str
    version: int
    status: ScriptStatus
