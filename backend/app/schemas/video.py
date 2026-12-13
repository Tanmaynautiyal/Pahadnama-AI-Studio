"""Video schemas."""
from pydantic import Field

from app.models.enums import VideoStatus
from app.schemas.base import ORMBase, TimestampedSchema


class VideoCreate(ORMBase):
    script_id: int | None = None
    title: str = Field(min_length=1, max_length=500)
    status: VideoStatus = VideoStatus.QUEUED


class VideoUpdate(ORMBase):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    status: VideoStatus | None = None
    output_path: str | None = Field(default=None, max_length=1024)
    duration_seconds: float | None = None
    error_message: str | None = Field(default=None, max_length=2000)


class VideoRead(TimestampedSchema):
    id: int
    script_id: int | None
    title: str
    status: VideoStatus
    output_path: str | None
    duration_seconds: float | None
    error_message: str | None
    render_spec: dict | None
    progress: int
