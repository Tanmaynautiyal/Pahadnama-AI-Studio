import re
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import func, select

from app.api.dependencies import DB, CurrentUser, Editor, ok
from app.core.config import settings as settings_cfg
from app.core.exceptions import ConflictError, ValidationAppError
from app.core.security import encrypt_secret
from app.models.ai import Attempt, Draft, Preferences
from app.models.research_source import ResearchSource
from app.models.script import Script
from app.models.topic import Topic
from app.services import editorial as ed
from app.services import providers, speech
from app.services import studio_pipeline as pipeline

router = APIRouter(prefix="/ai", tags=["Editorial"])

Name = Literal["gemini", "openrouter", "groq"]





async def preferences(db, user):
    return await db.get(Preferences, user.id) or Preferences(
        user_id=user.id, providers={}, primary="openrouter", daily=False
    )


class ProviderInput(BaseModel):
    provider: Name
    key: SecretStr | None = None
    model: str = Field(default="", max_length=200, pattern=r"^[A-Za-z0-9_.:/-]*$")
    unbilled: bool = False
    fallback: bool = False
    minute_limit: int = Field(3, ge=1, le=10)
    daily_limit: int = Field(15, ge=1, le=45)


@router.get("/settings")
async def settings(user: CurrentUser, db: DB):
    pref = await preferences(db, user)
    stats = await db.execute(
        select(
            Attempt.provider,
            func.count(),
            func.sum(Attempt.tokens),
            func.max(Attempt.retry_at),
        )
        .where(
            Attempt.user_id == user.id,
            Attempt.created_at > datetime.now(UTC) - timedelta(days=1),
        )
        .group_by(Attempt.provider)
    )
    return ok(
        {
            "daily": pref.daily,
            "primary": pref.primary,
            "providers": {
                name: {k: v for k, v in cfg.items() if k != "encrypted"}
                for name, cfg in pref.providers.items()
            },
            "env_configured": {
                "gemini": settings_cfg.has_env_ai_key("gemini"),
                "openrouter": settings_cfg.has_env_ai_key("openrouter"),
                "groq": settings_cfg.has_env_ai_key("groq"),
                "pexels": bool(settings_cfg.PEXELS_API_KEY),
                "pixabay": bool(settings_cfg.PIXABAY_API_KEY),
                "wikimedia": True,
                "tts_provider": settings_cfg.TTS_PROVIDER,
                "tts_ready": bool(speech.voice("en-IN") or speech.voice("hi-IN")),
                "allow_paid_apis": settings_cfg.ALLOW_PAID_APIS,
            },
            "usage": {
                name: {"calls": calls, "tokens": tokens, "retry_at": retry}
                for name, calls, tokens, retry in stats
            },
            "tasks": list(ed.TASKS),
            "categories": ed.CATEGORIES,
            "languages": ed.LANGUAGES,
        }
    )


@router.post("/test")
@router.post("/provider")
async def configure(
    payload: ProviderInput, user: CurrentUser, db: DB, request: Request
):
    pref = await preferences(db, user)
    name = payload.provider
    config = payload.model_dump(exclude={"key", "provider"})
    raw = payload.key.get_secret_value().strip() if payload.key else ""
    if raw and (not raw.isascii() or not raw.isprintable() or len(raw) > 512):
        raise ValidationAppError("Invalid key format.")
    config["encrypted"] = (
        encrypt_secret(raw)
        if raw
        else pref.providers.get(name, {}).get("encrypted")
    )
    if not config["encrypted"]:
        raise ValidationAppError("Enter an API key.")
    models = await providers.call(user.id, name, config)
    if request.url.path.endswith("/provider"):
        if payload.model not in models:
            raise ValidationAppError("Choose a currently available model.")
        pref.providers = {**pref.providers, name: config}
        db.add(pref)
        await db.commit()
    return ok({"models": sorted(models)})


@router.delete("/provider/{name}")
async def forget(name: Name, user: CurrentUser, db: DB):
    pref = await preferences(db, user)
    pref.providers = {k: v for k, v in pref.providers.items() if k != name}
    if name == "openrouter":
        pref.daily = False
    db.add(pref)
    await db.commit()
    return ok(True)


class Routine(BaseModel):
    primary: Name
    daily: bool


@router.post("/routine")
async def routine(payload: Routine, user: Editor, db: DB):
    pref = await preferences(db, user)
    if payload.daily:
        raise ValidationAppError("Use the automation schedule in Settings.")
    pref.primary, pref.daily = payload.primary, payload.daily
    db.add(pref)
    await db.commit()
    return ok(True)


class DailyTopicsRequest(BaseModel):
    category: str = Field(min_length=2, max_length=60)
    count: int = Field(default=3, ge=1, le=5)
    provider: Name | None = None


@router.post("/daily-topics")
async def discover_daily_topics(
    payload: DailyTopicsRequest, user: Editor, db: DB
) -> dict:
    """Discover fresh, non-duplicate Uttarakhand topics via Gemini (OpenRouter fallback)."""
    return ok(
        await pipeline.discover_daily_topics(
            db,
            user_id=user.id,
            category=payload.category,
            count=payload.count,
            provider=payload.provider,
        )
    )


class VideoPackageRequest(BaseModel):
    topic_id: int
    source_id: int
    language: Literal["Hindi", "English", "Garhwali", "Kumaoni"] = "Hindi"
    template: Literal["short", "reel", "documentary"] = "reel"
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"
    target_seconds: int = Field(default=45, ge=15, le=600)
    category: str | None = Field(default=None, max_length=60)
    provider: Name | None = None


@router.post("/video-package")
async def create_video_package(
    payload: VideoPackageRequest, user: Editor, db: DB
) -> dict:
    """Generate script, Hindi narration, storyboard, Google Vids prompt, and social metadata."""
    return ok(
        await pipeline.generate_video_package(
            db,
            user_id=user.id,
            topic_id=payload.topic_id,
            source_id=payload.source_id,
            language=payload.language,
            template=payload.template,
            aspect_ratio=payload.aspect_ratio,
            target_seconds=payload.target_seconds,
            category=payload.category,
            provider=payload.provider,
        )
    )


@router.post("/test-env/{name}")
async def test_env_provider(name: Name, user: CurrentUser) -> dict:
    """Test a server-side .env AI provider key without exposing the secret."""
    cfg = providers._env_config(name)
    if not cfg:
        raise ValidationAppError(f"No {name.upper()}_API_KEY configured in backend/.env.")
    models = await providers.call(user.id, name, cfg)
    return ok({"models": sorted(models), "source": "env"})


class Lookup(BaseModel):
    topic_id: int
    category: str


@router.post("/discover")
async def discover(payload: Lookup, user: Editor, db: DB):
    topic = await db.get(Topic, payload.topic_id)
    if not topic or not ed.REGION.search(topic.title + " " + (topic.description or "")):
        raise ValidationAppError(
            "Include Uttarakhand or उत्तराखंड in the topic title or notes."
        )
    known = set(
        await db.scalars(
            select(ResearchSource.url).where(ResearchSource.topic_id == topic.id)
        )
    )
    count = 0
    async for title, url, published in ed.discover(payload.category):
        if url not in known:
            db.add(
                ResearchSource(
                    topic_id=topic.id,
                    title=title,
                    url=url,
                    publication_date=published,
                    subject=payload.category,
                )
            )
            known.add(url)
            count += 1
            if count == 5:
                break
    await db.commit()
    return ok(count)


class Review(BaseModel):
    subject: str
    classification: Literal[
        "historical fact", "documented observation", "folklore", "uncertain"
    ]
    publication_date: date | None = None
    notes: str = Field(min_length=20, max_length=6000)
    verified: bool


@router.post("/sources/{source_id}")
async def review(source_id: int, payload: Review, user: Editor, db: DB):
    source = await db.get(ResearchSource, source_id, with_for_update=True)
    if not source or not ed.permitted(source.url) or not source.title:
        raise ValidationAppError(
            "Use a titled HTTPS source on gov.in, nic.in, ac.in or doi.org without query parameters."
        )
    if payload.publication_date and payload.publication_date > date.today():
        raise ValidationAppError("Publication date cannot be in the future.")
    source.publication_date = payload.publication_date
    if payload.subject not in ed.CATEGORIES:
        raise ValidationAppError("Invalid source subject.")
    source.subject = payload.subject
    source.content = payload.notes.strip()
    source.classification = payload.classification
    source.verification = "verified" if payload.verified else "pending"
    source.reviewer_id = user.id if payload.verified else None
    if payload.verified:
        ed.evidence(source)
    await db.commit()
    return ok(True)


class Generate(BaseModel):
    kind: str
    language: str
    source_id: int
    category: str
    passage: str = Field(default="", max_length=6000)
    provider: Name


@router.post("/generate")
async def generate(payload: Generate, user: Editor, db: DB):
    pref = await preferences(db, user)
    source = await db.get(ResearchSource, payload.source_id)
    return ok(
        await ed.compose(
            db,
            pref,
            source,
            payload.category,
            payload.kind,
            payload.language,
            payload.passage,
            payload.provider,
        )
    )


@router.get("/drafts")
async def drafts(user: CurrentUser, db: DB, offset: int = 0):
    rows = await db.scalars(
        select(Draft)
        .where(Draft.user_id == user.id)
        .order_by(Draft.id.desc())
        .offset(max(0, offset))
        .limit(11)
    )
    return ok(
        [
            {
                k: getattr(r, k)
                for k in (
                    "id",
                    "kind",
                    "heading",
                    "body",
                    "evidence",
                    "language",
                    "reviewed",
                    "provider",
                    "model",
                    "created_at",
                    "category",
                )
            }
            for r in rows
        ]
    )


class Approval(BaseModel):
    body: str = Field(min_length=1, max_length=12000)
    language_checked: bool
    facts_checked: Literal[True]


@router.post("/drafts/{draft_id}/approve")
async def approve(draft_id: int, payload: Approval, user: Editor, db: DB):
    draft = await db.get(Draft, draft_id, with_for_update=True)
    if not draft or draft.user_id != user.id or draft.reviewed:
        raise ConflictError("Draft unavailable or already reviewed.")
    if draft.language in ("Garhwali", "Kumaoni") and not payload.language_checked:
        raise ValidationAppError("Human language review required.")
    source = await db.get(ResearchSource, draft.source_id, with_for_update=True)
    if ed.evidence(source) != draft.evidence:
        raise ConflictError("Evidence changed. Generate a new draft.")
    ed.check_text(payload.body)
    if draft.language != "English" and not re.search(r"[\u0900-\u097f]", payload.body):
        raise ValidationAppError("Expected Devanagari text.")
    if not payload.body.strip():
        raise ValidationAppError("Empty draft.")
    draft.reviewed = True
    draft.body = payload.body
    content = (
        f"[{source.classification} · {draft.language}]\n{draft.body}\n\n{source.url}"
    )
    if draft.kind == "topic":
        await ed.unique_topic(db, draft.heading)
        db.add(Topic(title=draft.heading, description=content, created_by_id=user.id))
    if draft.kind == "script":
        db.add(Script(topic_id=source.topic_id, title=draft.heading, body=content))
    await db.commit()
    return ok(True)
