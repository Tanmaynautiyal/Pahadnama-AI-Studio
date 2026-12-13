"""Video model — a rendered video assembled from media assets."""
from sqlalchemy import JSON, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import VideoStatus
from app.models.mixins import TimestampMixin


class Video(Base, TimestampMixin):
    __tablename__ = "videos"

    id: Mapped[int] = mapped_column(primary_key=True)
    script_id: Mapped[int | None] = mapped_column(
        ForeignKey("scripts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[VideoStatus] = mapped_column(
        Enum(VideoStatus, name="video_status", native_enum=False),
        default=VideoStatus.QUEUED,
        nullable=False,
        index=True,
    )
    output_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(2000), nullable=True)

    render_spec: Mapped[dict | None] = mapped_column(JSON)
    progress: Mapped[int] = mapped_column(default=0, server_default="0")
    script = relationship("Script")
    tracks = relationship(
        "VideoMediaTrack", back_populates="video", cascade="all, delete-orphan"
    )
    scheduled_posts = relationship(
        "ScheduledPost", back_populates="video", cascade="all, delete-orphan"
    )
