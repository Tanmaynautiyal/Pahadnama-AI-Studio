"""MediaAsset model — uploaded/generated images, audio, video clips."""
from sqlalchemy import JSON, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import MediaAssetStatus, MediaAssetType
from app.models.mixins import TimestampMixin


class MediaAsset(Base, TimestampMixin):
    __tablename__ = "media_assets"

    id: Mapped[int] = mapped_column(primary_key=True)
    script_id: Mapped[int | None] = mapped_column(
        ForeignKey("scripts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    asset_type: Mapped[MediaAssetType] = mapped_column(
        Enum(MediaAssetType, name="media_asset_type", native_enum=False), nullable=False
    )
    status: Mapped[MediaAssetStatus] = mapped_column(
        Enum(MediaAssetStatus, name="media_asset_status", native_enum=False),
        default=MediaAssetStatus.UPLOADED,
        nullable=False,
        index=True,
    )
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(nullable=True)

    provenance: Mapped[dict | None] = mapped_column(JSON)
    script = relationship("Script", back_populates="media_assets")
    video_tracks = relationship(
        "VideoMediaTrack", back_populates="media_asset", cascade="all, delete-orphan"
    )
