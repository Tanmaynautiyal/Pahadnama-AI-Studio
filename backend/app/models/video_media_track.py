"""VideoMediaTrack association — which media assets appear in which video, in order."""
from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class VideoMediaTrack(Base):
    __tablename__ = "video_media_tracks"
    __table_args__ = (
        UniqueConstraint("video_id", "position", name="uq_video_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[int] = mapped_column(
        ForeignKey("videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_asset_id: Mapped[int] = mapped_column(
        ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    video = relationship("Video", back_populates="tracks")
    media_asset = relationship("MediaAsset", back_populates="video_tracks")
