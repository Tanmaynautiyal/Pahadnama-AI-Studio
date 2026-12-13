"""ScheduledPost schemas."""
from datetime import datetime

from pydantic import Field, FutureDatetime

from app.models.enums import ScheduledPostStatus
from app.schemas.base import ORMBase, TimestampedSchema


class ScheduledPostCreate(ORMBase):
    video_id: int
    social_account_id: int
    caption: str | None = Field(default=None, max_length=5000)
    scheduled_for: FutureDatetime


class ScheduledPostUpdate(ORMBase):
    caption: str | None = Field(default=None, max_length=5000)
    status: ScheduledPostStatus | None = None
    scheduled_for: FutureDatetime | None = None


class ScheduledPostRead(TimestampedSchema):
    id: int
    video_id: int
    social_account_id: int
    caption: str | None
    status: ScheduledPostStatus
    scheduled_for: datetime
    published_at: datetime | None
    external_post_url: str | None
    error_message: str | None
