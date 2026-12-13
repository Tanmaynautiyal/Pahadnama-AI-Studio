"""Model registry — import all models here so Base.metadata sees them."""
from app.models.ai import Attempt, Draft, Preferences
from app.models.automation import Connection, Consent, Delivery, Routine, Run
from app.models.generation_job import GenerationJob
from app.models.journal import Article, Audience, Insight
from app.models.media_asset import MediaAsset
from app.models.refresh_token import RefreshToken
from app.models.research_source import ResearchSource
from app.models.scheduled_post import ScheduledPost
from app.models.script import Script
from app.models.social_account import SocialAccount
from app.models.topic import Topic
from app.models.user import User
from app.models.video import Video
from app.models.video_media_track import VideoMediaTrack

__all__ = [
    "Article",
    "Attempt",
    "Audience",
    "Connection",
    "Consent",
    "Delivery",
    "Draft",
    "GenerationJob",
    "Insight",
    "MediaAsset",
    "Preferences",
    "RefreshToken",
    "ResearchSource",
    "Routine",
    "Run",
    "ScheduledPost",
    "Script",
    "SocialAccount",
    "Topic",
    "User",
    "Video",
    "VideoMediaTrack",
]
