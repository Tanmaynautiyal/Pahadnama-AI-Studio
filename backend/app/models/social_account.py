"""SocialAccount model — a connected external platform account per user."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import SocialPlatform
from app.models.mixins import TimestampMixin


class SocialAccount(Base, TimestampMixin):
    __tablename__ = "social_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[SocialPlatform] = mapped_column(
        Enum(SocialPlatform, name="social_platform", native_enum=False), nullable=False
    )
    # Encrypted-at-rest credentials/tokens live in a vault; we store references.
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    external_account_id: Mapped[str | None] = mapped_column(String(500), nullable=True)
    access_token_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    refresh_token_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="social_accounts")
    scheduled_posts = relationship(
        "ScheduledPost", back_populates="social_account", cascade="all, delete-orphan"
    )
