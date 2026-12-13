"""Enum type definitions shared across models and schemas."""
import enum


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


class SourceStatus(str, enum.Enum):
    PENDING = "pending"
    FETCHED = "fetched"
    FAILED = "failed"


class ScriptStatus(str, enum.Enum):
    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"


class MediaAssetType(str, enum.Enum):
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"


class MediaAssetStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class VideoStatus(str, enum.Enum):
    CANCELLED = "cancelled"
    QUEUED = "queued"
    RENDERING = "rendering"
    COMPLETED = "completed"
    FAILED = "failed"


class ScheduledPostStatus(str, enum.Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"


class SocialPlatform(str, enum.Enum):
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"
    X = "x"


class JobType(str, enum.Enum):
    RESEARCH = "research"
    SCRIPT = "script"
    TTS = "tts"
    VIDEO_RENDER = "video_render"


class JobStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TopicStatus(str, enum.Enum):
    IDEA = "idea"
    RESEARCHING = "researching"
    READY = "ready"
    ARCHIVED = "archived"
