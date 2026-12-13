"""SocialAccount schemas."""
from datetime import datetime

from pydantic import Field

from app.models.enums import SocialPlatform
from app.schemas.base import ORMBase, TimestampedSchema


class SocialAccountCreate(ORMBase):
    user_id: int
    platform: SocialPlatform
    account_name: str = Field(min_length=1, max_length=255)
    external_account_id: str | None = Field(default=None, max_length=500)
    access_token_ref: str | None = Field(default=None, max_length=500)
    refresh_token_ref: str | None = Field(default=None, max_length=500)
    token_expires_at: datetime | None = None


class SocialAccountUpdate(ORMBase):
    account_name: str | None = Field(default=None, min_length=1, max_length=255)
    is_active: bool | None = None
    access_token_ref: str | None = Field(default=None, max_length=500)
    refresh_token_ref: str | None = Field(default=None, max_length=500)
    token_expires_at: datetime | None = None


class SocialAccountRead(TimestampedSchema):
    id: int
    user_id: int
    platform: SocialPlatform
    account_name: str
    external_account_id: str | None
    is_active: bool
    token_expires_at: datetime | None
