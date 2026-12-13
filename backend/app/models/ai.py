from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin


class Preferences(Base):
    __tablename__ = "ai_preferences"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    providers: Mapped[dict] = mapped_column(JSON, default=dict)
    daily: Mapped[bool] = mapped_column(default=False)
    primary: Mapped[str] = mapped_column(default="openrouter")
    last_day: Mapped[str | None]


class Attempt(TimestampMixin, Base):
    __tablename__ = "ai_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(index=True)
    provider: Mapped[str]
    model: Mapped[str]
    outcome: Mapped[str] = mapped_column(default="pending")
    tokens: Mapped[int] = mapped_column(default=0)
    retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Draft(TimestampMixin, Base):
    __tablename__ = "ai_drafts"
    __table_args__ = (UniqueConstraint("user_id", "signature"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source_id: Mapped[int] = mapped_column(
        ForeignKey("research_sources.id", ondelete="CASCADE")
    )
    evidence: Mapped[dict] = mapped_column(JSON)
    signature: Mapped[str]
    kind: Mapped[str]
    language: Mapped[str]
    category: Mapped[str]
    heading: Mapped[str]
    body: Mapped[str]
    reviewed: Mapped[bool] = mapped_column(default=False)
    provider: Mapped[str]
    model: Mapped[str]
