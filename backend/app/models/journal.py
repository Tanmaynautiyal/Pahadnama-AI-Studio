from datetime import date, datetime

from sqlalchemy import JSON, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import utcnow


class Article(Base):
    __tablename__="journal_articles"
    id:Mapped[int]=mapped_column(primary_key=True)
    author:Mapped[int]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"))
    source_id:Mapped[int]=mapped_column(ForeignKey("research_sources.id",ondelete="CASCADE"),index=True)
    reviewed:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    published:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow,index=True)
    category:Mapped[str]=mapped_column(index=True)
    title:Mapped[str]
    body:Mapped[str]
    advisory:Mapped[str]
    credit:Mapped[str]
    video_id:Mapped[int|None]=mapped_column(ForeignKey("videos.id",ondelete="CASCADE"))
    checksum:Mapped[str|None]

class Audience(Base):
    __tablename__="audience_samples"
    account:Mapped[int]=mapped_column(ForeignKey("social_accounts.id",ondelete="CASCADE"),primary_key=True)
    day:Mapped[date]=mapped_column(primary_key=True)
    followers:Mapped[int]
    sampled:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class Insight(Base):
    __tablename__="delivery_insights"
    delivery:Mapped[int]=mapped_column(ForeignKey("studio_deliveries.id",ondelete="CASCADE"),primary_key=True)
    metrics:Mapped[dict]=mapped_column(JSON)
    sampled:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

