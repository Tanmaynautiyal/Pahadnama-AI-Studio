"""Public read-only endpoints for Pahadnama and Editor publishing endpoints."""

from typing import Literal

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.dependencies import DB, Editor, ok
from app.core.exceptions import NotFoundError
from app.core.responses import paginated
from app.models.journal import Article
from app.models.research_source import ResearchSource
from app.services import journal as svc
from app.services import render

public_router = APIRouter(prefix="/public", tags=["Public Pahadnama"])
journal_router = APIRouter(prefix="/journal", tags=["Journal Publishing"])


@public_router.get("/categories")
async def categories() -> dict:
    return ok(svc.PUBLIC_CATEGORIES)


@public_router.get("/articles")
async def list_articles(
    db: DB,
    category: str | None = Query(None, max_length=60),
    q: str | None = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
) -> dict:
    items, total = await svc.list_public_articles(
        db, category=category, q=q, page=page, page_size=page_size
    )
    return paginated(items, page=page, page_size=page_size, total_items=total)


@public_router.get("/articles/{article_id}")
async def get_article(article_id: int, db: DB) -> dict:
    return ok(await svc.get_public_article(db, article_id))


@public_router.get("/videos")
async def list_videos(
    db: DB,
    category: str | None = Query(None, max_length=60),
    q: str | None = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
) -> dict:
    items, total = await svc.list_public_videos(
        db, category=category, q=q, page=page, page_size=page_size
    )
    return paginated(items, page=page, page_size=page_size, total_items=total)


@public_router.get("/videos/{video_id}/{kind}")
async def stream_video_asset(
    video_id: int,
    kind: Literal["stream", "thumbnail", "subtitles"],
    db: DB,
):
    video = await svc.get_approved_public_video(db, video_id)
    if kind == "stream":
        path = render.asset_path(video.output_path)
        media_type = "video/mp4"
    elif kind == "thumbnail":
        path = render.asset_path(video.thumbnail_path)
        media_type = "image/jpeg"
    else:
        path = render.asset_path(video.subtitle_path)
        media_type = "text/plain; charset=utf-8"
    if not path.is_file():
        raise NotFoundError("Media file is unavailable.")
    return FileResponse(path, media_type=media_type)


@public_router.get("/sources")
async def list_verified_sources(db: DB) -> dict:
    """Return verified research sources only."""
    rows = await db.scalars(
        select(ResearchSource)
        .where(
            ResearchSource.verification == "verified",
            ResearchSource.reviewer_id.is_not(None),
        )
        .order_by(ResearchSource.id.desc())
        .limit(100)
    )
    return ok(
        [
            {
                "id": s.id,
                "title": s.title,
                "url": s.url,
                "publication_date": s.publication_date.isoformat()
                if s.publication_date
                else None,
                "classification": s.classification,
            }
            for s in rows
        ]
    )


class PublishArticleInput(BaseModel):
    source_id: int
    category: str = Field(min_length=2, max_length=60)
    title: str = Field(min_length=3, max_length=240)
    body: str = Field(min_length=40, max_length=30000)
    advisory: str = Field(default="", max_length=2000)
    credit: str = Field(min_length=2, max_length=500)
    video_id: int | None = None


@journal_router.post("/articles", status_code=201)
async def create_journal_article(
    payload: PublishArticleInput, user: Editor, db: DB
) -> dict:
    article = await svc.publish_article(
        db,
        author_id=user.id,
        source_id=payload.source_id,
        category=payload.category,
        title=payload.title,
        body=payload.body,
        advisory=payload.advisory,
        credit=payload.credit,
        video_id=payload.video_id,
    )
    return ok({"id": article.id, "published_at": article.published.isoformat()})


@journal_router.delete("/articles/{article_id}")
async def delete_journal_article(article_id: int, user: Editor, db: DB) -> dict:
    article = await db.get(Article, article_id)
    if not article:
        raise NotFoundError("Article not found.")
    await db.delete(article)
    await db.commit()
    return ok(True)
