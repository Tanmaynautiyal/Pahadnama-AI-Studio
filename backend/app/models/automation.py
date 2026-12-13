from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, utcnow


class Routine(TimestampMixin, Base):
    __tablename__ = "studio_routines"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    options: Mapped[dict] = mapped_column(JSON)


class Run(TimestampMixin, Base):
    __tablename__ = "studio_runs"
    __table_args__ = (
        UniqueConstraint("user_id", "day", "slot"),
        UniqueConstraint("fingerprint"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    day: Mapped[str]
    slot: Mapped[int]
    plan: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(default="queued", index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    due: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    fingerprint: Mapped[str | None]
    video_id: Mapped[int | None] = mapped_column(
        ForeignKey("videos.id", ondelete="SET NULL")
    )
    error: Mapped[str | None]
    research: Mapped[list] = mapped_column(JSON, default=list)
    title: Mapped[str | None]
    seen: Mapped[bool] = mapped_column(default=False)


class Consent(Base):
    __tablename__ = "studio_consents"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    platform: Mapped[str]
    page: Mapped[str]
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Connection(Base):
    __tablename__ = "studio_connections"
    account_id: Mapped[int] = mapped_column(
        ForeignKey("social_accounts.id", ondelete="CASCADE"), primary_key=True
    )
    page: Mapped[str]
    encrypted: Mapped[str]
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Delivery(TimestampMixin, Base):
    __tablename__ = "studio_deliveries"
    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(
        ForeignKey("scheduled_posts.id", ondelete="RESTRICT"), unique=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    fingerprint: Mapped[str] = mapped_column(unique=True)
    file_digest: Mapped[str]
    state: Mapped[str] = mapped_column(default="approved")
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    remote_id: Mapped[str | None]
    container_id: Mapped[str | None]
    metadata_snapshot: Mapped[dict] = mapped_column(JSON)
    seen: Mapped[bool] = mapped_column(default=False)
