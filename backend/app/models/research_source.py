"""ResearchSource model — a reference URL/document gathered for a topic."""
from datetime import date

from sqlalchemy import Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import SourceStatus
from app.models.mixins import TimestampMixin


class ResearchSource(Base, TimestampMixin):
    __tablename__ = "research_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[SourceStatus] = mapped_column(
        Enum(SourceStatus, name="source_status", native_enum=False),
        default=SourceStatus.PENDING,
        nullable=False,
    )

    publication_date: Mapped[date | None]
    subject: Mapped[str] = mapped_column(default="culture")
    verification: Mapped[str] = mapped_column(default="pending")
    classification: Mapped[str] = mapped_column(default="uncertain")
    reviewer_id: Mapped[int | None]

    topic = relationship("Topic", back_populates="sources")
