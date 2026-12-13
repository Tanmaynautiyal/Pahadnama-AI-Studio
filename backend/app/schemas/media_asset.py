"""MediaAsset schemas."""
from pydantic import Field

from app.models.enums import MediaAssetStatus, MediaAssetType
from app.schemas.base import ORMBase, TimestampedSchema


class MediaAssetCreate(ORMBase):
    script_id: int | None = None
    asset_type: MediaAssetType
    file_path: str = Field(min_length=1, max_length=1024)
    original_filename: str | None = Field(default=None, max_length=500)
    mime_type: str | None = Field(default=None, max_length=255)
    size_bytes: int | None = None
    duration_seconds: float | None = None


class MediaAssetUpdate(ORMBase):
    status: MediaAssetStatus | None = None
    duration_seconds: float | None = None


class MediaAssetRead(TimestampedSchema):
    id: int
    script_id: int | None
    asset_type: MediaAssetType
    status: MediaAssetStatus
    file_path: str
    original_filename: str | None
    mime_type: str | None
    size_bytes: int | None
    duration_seconds: float | None
    provenance: dict | None
