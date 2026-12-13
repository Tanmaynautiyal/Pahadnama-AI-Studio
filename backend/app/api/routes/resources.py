"""Resource routers built from the shared CRUD factory.

All resource endpoints require an authenticated user; writes are further
restricted to editors and admins. User accounts are managed through
/auth (self-service) and /users (admin-only).
"""
from fastapi import APIRouter, Depends

from app.api.crud_factory import build_crud_router
from app.api.dependencies import RequireEditor, get_current_user
from app.repositories import (
    GenerationJobRepository,
    MediaAssetRepository,
    ResearchSourceRepository,
    ScheduledPostRepository,
    ScriptRepository,
    SocialAccountRepository,
    TopicRepository,
    VideoRepository,
)
from app.schemas.generation_job import (
    GenerationJobCreate,
    GenerationJobRead,
    GenerationJobUpdate,
)
from app.schemas.media_asset import MediaAssetCreate, MediaAssetRead, MediaAssetUpdate
from app.schemas.research_source import (
    ResearchSourceCreate,
    ResearchSourceRead,
    ResearchSourceUpdate,
)
from app.schemas.scheduled_post import (
    ScheduledPostCreate,
    ScheduledPostRead,
    ScheduledPostUpdate,
)
from app.schemas.script import ScriptCreate, ScriptRead, ScriptUpdate
from app.schemas.social_account import (
    SocialAccountCreate,
    SocialAccountRead,
    SocialAccountUpdate,
)
from app.schemas.topic import TopicCreate, TopicRead, TopicUpdate
from app.schemas.video import VideoCreate, VideoRead, VideoUpdate
from app.services.crud import CRUDService

# Auth guard applied to every generated resource endpoint: any authenticated
# user may read; mutation endpoints additionally require editor/admin.
_authenticated = [Depends(get_current_user)]
_editor_only = [Depends(RequireEditor)]

topics_router = build_crud_router(
    prefix="/topics",
    tags=["topics"],
    read_schema=TopicRead,
    create_schema=TopicCreate,
    update_schema=TopicUpdate,
    service_factory=lambda session: CRUDService(TopicRepository(session)),
    filter_fields=("status",),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

research_sources_router = build_crud_router(
    prefix="/research-sources",
    tags=["research-sources"],
    read_schema=ResearchSourceRead,
    create_schema=ResearchSourceCreate,
    update_schema=ResearchSourceUpdate,
    service_factory=lambda session: CRUDService(ResearchSourceRepository(session)),
    filter_fields=("status", "topic_id"),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

scripts_router = build_crud_router(
    prefix="/scripts",
    tags=["scripts"],
    read_schema=ScriptRead,
    create_schema=ScriptCreate,
    update_schema=ScriptUpdate,
    service_factory=lambda session: CRUDService(ScriptRepository(session)),
    filter_fields=("status", "topic_id"),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

media_assets_router = build_crud_router(
    prefix="/media-assets",
    tags=["media-assets"],
    read_schema=MediaAssetRead,
    create_schema=MediaAssetCreate,
    update_schema=MediaAssetUpdate,
    service_factory=lambda session: CRUDService(MediaAssetRepository(session)),
    filter_fields=("status", "asset_type"),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

videos_router = build_crud_router(
    prefix="/videos",
    tags=["videos"],
    read_schema=VideoRead,
    create_schema=VideoCreate,
    update_schema=VideoUpdate,
    service_factory=lambda session: CRUDService(VideoRepository(session)),
    filter_fields=("status",),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

scheduled_posts_router = build_crud_router(
    prefix="/scheduled-posts",
    read_only=True,
    tags=["scheduled-posts"],
    read_schema=ScheduledPostRead,
    create_schema=ScheduledPostCreate,
    update_schema=ScheduledPostUpdate,
    service_factory=lambda session: CRUDService(ScheduledPostRepository(session)),
    filter_fields=("status", "video_id", "social_account_id"),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

social_accounts_router = build_crud_router(
    prefix="/social-accounts",
    read_only=True,
    tags=["social-accounts"],
    read_schema=SocialAccountRead,
    create_schema=SocialAccountCreate,
    update_schema=SocialAccountUpdate,
    service_factory=lambda session: CRUDService(SocialAccountRepository(session)),
    filter_fields=("platform", "user_id"),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

generation_jobs_router = build_crud_router(
    prefix="/generation-jobs",
    tags=["generation-jobs"],
    read_schema=GenerationJobRead,
    create_schema=GenerationJobCreate,
    update_schema=GenerationJobUpdate,
    service_factory=lambda session: CRUDService(GenerationJobRepository(session)),
    filter_fields=("status", "job_type", "user_id"),
    dependencies=_authenticated,
    write_dependencies=_editor_only,
)

resources_router = APIRouter()
resources_router.include_router(topics_router)
resources_router.include_router(research_sources_router)
resources_router.include_router(scripts_router)
resources_router.include_router(media_assets_router)
resources_router.include_router(videos_router)
resources_router.include_router(scheduled_posts_router)
resources_router.include_router(social_accounts_router)
resources_router.include_router(generation_jobs_router)
