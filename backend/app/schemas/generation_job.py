"""GenerationJob schemas."""
from datetime import datetime

from pydantic import Field

from app.models.enums import JobStatus, JobType
from app.schemas.base import ORMBase, TimestampedSchema


class GenerationJobCreate(ORMBase):
    job_type: JobType
    user_id: int | None = None
    target_type: str | None = Field(default=None, max_length=100)
    target_id: int | None = None
    payload: str | None = None


class GenerationJobUpdate(ORMBase):
    status: JobStatus | None = None
    error_message: str | None = Field(default=None, max_length=2000)


class GenerationJobRead(TimestampedSchema):
    id: int
    job_type: JobType
    status: JobStatus
    user_id: int | None
    target_type: str | None
    target_id: int | None
    payload: str | None
    started_at: datetime | None
    finished_at: datetime | None
    error_message: str | None
