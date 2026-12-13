"""Public Pahadnama journal & approved-content publishing service."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.enums import ScriptStatus, VideoStatus
from app.models.journal import Article
from app.models.research_source import ResearchSource
from app.models.script import Script
from app.models.topic import Topic
from app.models.user import User
from app.models.video import Video
from app.services import editorial as ed
from app.services import production

PUBLIC_CATEGORIES: list[dict[str, str]] = [
    {"slug": "destinations", "label": "Destinations", "source_category": "tourism"},
    {"slug": "trekking", "label": "Trekking", "source_category": "trekking"},
    {"slug": "culture", "label": "Culture", "source_category": "culture"},
    {"slug": "history", "label": "History", "source_category": "history"},
    {"slug": "villages", "label": "Villages", "source_category": "villages"},
    {"slug": "mountains", "label": "Mountains", "source_category": "mountains"},
    {"slug": "plants", "label": "Himalayan Plants", "source_category": "plants"},
    {"slug": "flowers", "label": "Flowers", "source_category": "flowers"},
    {"slug": "stories", "label": "Stories", "source_category": "folklore"},
]

CATEGORY_ALIASES: dict[str, set[str]] = {
    "destinations": {"destinations", "tourism"},
    "tourism": {"destinations", "tourism"},
    "trekking": {"trekking"},
    "culture": {"culture", "festivals", "food"},
    "history": {"history"},
    "villages": {"villages"},
    "mountains": {"mountains"},
    "plants": {"plants", "himalayan plants", "himalayan biodiversity"},
    "flowers": {"flowers"},
    "stories": {"stories", "folklore"},
}


def _category_filter_values(category: str | None) -> set[str] | None:
    if not category:
        return None
    norm = category.strip().lower()
    return CATEGORY_ALIASES.get(norm, {norm})


def _serialize_article(
    article: Article,
    source: ResearchSource,
    author_name: str,
    video: Video | None,
) -> dict[str, Any]:
    has_approved_video = bool(
        video
        and video.status == VideoStatus.COMPLETED
        and video.output_path
        and production.can_publish(video.render_spec)
    )
    return {
        "id": article.id,
        "title": article.title,
        "body": article.body,
        "excerpt": (article.body[:240].rsplit(" ", 1)[0] + "…")
        if len(article.body) > 240
        else article.body,
        "category": article.category,
        "advisory": article.advisory,
        "credit": article.credit,
        "author_name": author_name,
        "reviewed_at": article.reviewed.isoformat(),
        "published_at": article.published.isoformat(),
        "source": {
            "id": source.id,
            "title": source.title,
            "url": source.url,
            "publication_date": source.publication_date.isoformat()
            if source.publication_date
            else None,
            "classification": source.classification,
        },
        "video": (
            {
                "id": video.id,
                "title": video.title,
                "duration_seconds": video.duration_seconds,
                "stream_url": f"/api/v1/public/videos/{video.id}/stream",
                "thumbnail_url": f"/api/v1/public/videos/{video.id}/thumbnail",
                "subtitles_url": f"/api/v1/public/videos/{video.id}/subtitles",
                "credits": (video.render_spec or {}).get("credits", {}),
            }
            if has_approved_video and video is not None
            else None
        ),
    }


async def list_public_articles(
    db: AsyncSession,
    *,
    category: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 12,
) -> tuple[list[dict[str, Any]], int]:
    """Return paginated approved articles with verified sources and optional approved videos."""
    stmt = (
        select(Article, ResearchSource, User.full_name, Video)
        .join(ResearchSource, Article.source_id == ResearchSource.id)
        .join(User, Article.author == User.id)
        .outerjoin(Video, Article.video_id == Video.id)
        .where(
            ResearchSource.verification == "verified",
            ResearchSource.reviewer_id.is_not(None),
        )
    )
    count_stmt = (
        select(func.count())
        .select_from(Article)
        .join(ResearchSource, Article.source_id == ResearchSource.id)
        .where(
            ResearchSource.verification == "verified",
            ResearchSource.reviewer_id.is_not(None),
        )
    )

    cats = _category_filter_values(category)
    if cats:
        cat_cond = func.lower(Article.category).in_(cats)
        stmt = stmt.where(cat_cond)
        count_stmt = count_stmt.where(cat_cond)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        search_cond = or_(
            Article.title.ilike(pattern),
            Article.body.ilike(pattern),
            Article.category.ilike(pattern),
            ResearchSource.title.ilike(pattern),
        )
        stmt = stmt.where(search_cond)
        count_stmt = count_stmt.where(search_cond)

    total = int((await db.execute(count_stmt)).scalar_one())
    rows = await db.execute(
        stmt.order_by(Article.published.desc(), Article.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [
        _serialize_article(article, source, author_name, video)
        for article, source, author_name, video in rows
    ]
    return items, total


async def get_public_article(db: AsyncSession, article_id: int) -> dict[str, Any]:
    row = (
        await db.execute(
            select(Article, ResearchSource, User.full_name, Video)
            .join(ResearchSource, Article.source_id == ResearchSource.id)
            .join(User, Article.author == User.id)
            .outerjoin(Video, Article.video_id == Video.id)
            .where(
                Article.id == article_id,
                ResearchSource.verification == "verified",
                ResearchSource.reviewer_id.is_not(None),
            )
        )
    ).first()
    if not row:
        raise NotFoundError("Article not found or not approved for publication.")
    article, source, author_name, video = row
    return _serialize_article(article, source, author_name, video)


async def list_public_videos(
    db: AsyncSession,
    *,
    category: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 12,
) -> tuple[list[dict[str, Any]], int]:
    """Return completed, rights-cleared videos linked to approved articles or approved scripts."""
    stmt = (
        select(Video, Script, Topic, Article)
        .outerjoin(Script, Video.script_id == Script.id)
        .outerjoin(Topic, Script.topic_id == Topic.id)
        .outerjoin(Article, Article.video_id == Video.id)
        .where(
            Video.status == VideoStatus.COMPLETED,
            Video.output_path.is_not(None),
            or_(
                Article.id.is_not(None),
                Script.status == ScriptStatus.APPROVED,
            ),
        )
    )
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Video.title.ilike(pattern),
                Topic.title.ilike(pattern),
                Article.title.ilike(pattern),
            )
        )
    cats = _category_filter_values(category)
    if cats:
        stmt = stmt.where(func.lower(Article.category).in_(cats))

    rows = list((await db.execute(stmt.order_by(Video.id.desc()))).all())
    approved = []
    for video, script, topic, article in rows:
        if not production.can_publish(video.render_spec):
            continue
        approved.append(
            {
                "id": video.id,
                "title": video.title,
                "duration_seconds": video.duration_seconds,
                "category": article.category if article else "stories",
                "article_id": article.id if article else None,
                "topic_title": topic.title if topic else None,
                "script_title": script.title if script else None,
                "published_at": (
                    article.published if article else video.updated_at
                ).isoformat(),
                "stream_url": f"/api/v1/public/videos/{video.id}/stream",
                "thumbnail_url": f"/api/v1/public/videos/{video.id}/thumbnail",
                "subtitles_url": f"/api/v1/public/videos/{video.id}/subtitles",
                "credits": (video.render_spec or {}).get("credits", {}),
            }
        )
    total = len(approved)
    start = (page - 1) * page_size
    return approved[start : start + page_size], total


async def get_approved_public_video(db: AsyncSession, video_id: int) -> Video:
    row = (
        await db.execute(
            select(Video, Script, Article)
            .outerjoin(Script, Video.script_id == Script.id)
            .outerjoin(Article, Article.video_id == Video.id)
            .where(
                Video.id == video_id,
                Video.status == VideoStatus.COMPLETED,
                Video.output_path.is_not(None),
                or_(
                    Article.id.is_not(None),
                    Script.status == ScriptStatus.APPROVED,
                ),
            )
        )
    ).first()
    if not row:
        raise NotFoundError("Video not found or not approved for public viewing.")
    video = row[0]
    if not production.can_publish(video.render_spec):
        raise NotFoundError("Video rights are not cleared for public viewing.")
    return video


async def publish_article(
    db: AsyncSession,
    *,
    author_id: int,
    source_id: int,
    category: str,
    title: str,
    body: str,
    advisory: str,
    credit: str,
    video_id: int | None = None,
) -> Article:
    """Publish a reviewed article backed by a verified ResearchSource and optional cleared Video."""
    source = await db.get(ResearchSource, source_id)
    ed.evidence(source)  # Validates verified status, reviewer_id, permitted URL, Uttarakhand region

    if video_id is not None:
        await production.publish_check(db, video_id)

    checksum = hashlib.sha256(
        f"{source_id}:{category}:{title.strip()}:{body.strip()}".encode()
    ).hexdigest()
    now = datetime.now(UTC)
    article = Article(
        author=author_id,
        source_id=source_id,
        reviewed=now,
        published=now,
        category=category.strip().lower(),
        title=title.strip(),
        body=body.strip(),
        advisory=advisory.strip(),
        credit=credit.strip(),
        video_id=video_id,
        checksum=checksum,
    )
    db.add(article)
    await db.commit()
    await db.refresh(article)
    return article
