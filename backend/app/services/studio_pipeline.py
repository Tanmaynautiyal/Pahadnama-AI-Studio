"""Semi-automated Uttarakhand content & Google Vids package generation (free-first)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ValidationAppError
from app.models.ai import Draft, Preferences
from app.models.enums import ScriptStatus, TopicStatus
from app.models.research_source import ResearchSource
from app.models.script import Script
from app.models.topic import Topic
from app.services import editorial as ed
from app.services import providers


class ScenePlan(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    narration: str = Field(min_length=4, max_length=600)
    caption: str = Field(min_length=2, max_length=160)
    visual_query: str = Field(min_length=2, max_length=80)
    storyboard_note: str = Field(default="", max_length=300)
    seconds: float = Field(default=5.0, ge=2.0, le=60.0)


class VideoPackageOutput(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    title: str = Field(min_length=4, max_length=120)
    description: str = Field(min_length=10, max_length=2500)
    instagram_caption: str = Field(default="", max_length=2200)
    facebook_caption: str = Field(default="", max_length=2200)
    hashtags: list[str] = Field(min_length=1, max_length=20)
    thumbnail_concept: str = Field(default="", max_length=600)
    hindi_narration: str = Field(default="", max_length=4000)
    google_vids_prompt: str = Field(min_length=20, max_length=4000)
    scenes: list[ScenePlan] = Field(min_length=2, max_length=20)


class DailyTopicIdea(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=10, max_length=600)
    category: str = Field(default="culture", max_length=60)


class DailyTopicsOutput(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    topics: list[DailyTopicIdea] = Field(min_length=1, max_length=5)


async def discover_daily_topics(
    db: AsyncSession,
    *,
    user_id: int,
    category: str,
    count: int = 3,
    provider: Literal["gemini", "openrouter", "groq"] | None = None,
) -> dict:
    """Discover fresh, non-duplicate Uttarakhand topics via Gemini (OpenRouter fallback)."""
    if category not in ed.CATEGORIES:
        raise ValidationAppError("Select a supported Uttarakhand category.")

    existing_titles = list(await db.scalars(select(Topic.title)))
    existing_keys = {ed.normalize(t) for t in existing_titles}

    pref = await db.get(Preferences, user_id) or Preferences(
        user_id=user_id, providers={}, primary="gemini", daily=False
    )

    sample_existing = ", ".join(existing_titles[:25]) or "None yet"
    prompt = (
        f"You are an editorial researcher for WANDERING UTTARAKHAND AI Studio. "
        f"Suggest {count} specific, original, verifiable Uttarakhand topic ideas in the category '{category}'. "
        f"Each title MUST include 'Uttarakhand' or a specific Uttarakhand place/subject. "
        f"Avoid duplicating these existing topics: {sample_existing}. "
        f"Do not include medical claims, citations, or trekking directions. "
        f'Return strict JSON: {{"topics": [{{"title": "...", "description": "...", "category": "{category}"}}]}}.'
    )

    raw_dict, used_provider = await providers.generate(
        pref, prompt, primary=provider, raw_json=True
    )
    try:
        parsed = DailyTopicsOutput.model_validate(raw_dict)
    except ValidationError:
        raise ValidationAppError("AI provider returned invalid topic suggestions.") from None

    created: list[dict] = []
    skipped_duplicates: list[str] = []
    for idea in parsed.topics:
        ed.check_text(idea.title)
        ed.check_text(idea.description)
        key = ed.normalize(idea.title)
        if not key or key in existing_keys:
            skipped_duplicates.append(idea.title)
            continue
        try:
            await ed.unique_topic(db, idea.title)
        except ConflictError:
            skipped_duplicates.append(idea.title)
            continue
        existing_keys.add(key)
        topic = Topic(
            title=idea.title,
            description=f"[{category}] {idea.description}",
            status=TopicStatus.IDEA,
        )
        db.add(topic)
        await db.flush()
        created.append({"id": topic.id, "title": topic.title, "category": category})

    await db.commit()
    return {
        "provider": used_provider,
        "created": created,
        "skipped_duplicates": skipped_duplicates,
    }


async def generate_video_package(
    db: AsyncSession,
    *,
    user_id: int,
    topic_id: int,
    source_id: int,
    language: Literal["Hindi", "English", "Garhwali", "Kumaoni"],
    template: Literal["short", "reel", "documentary"],
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16",
    target_seconds: int = 45,
    category: str | None = None,
    provider: Literal["gemini", "openrouter", "groq"] | None = None,
) -> dict:
    """Generate script, Hindi narration, storyboard, Google Vids prompt, and social copy."""
    topic = await db.get(Topic, topic_id)
    if not topic:
        raise ValidationAppError("Topic not found.")
    source = await db.get(ResearchSource, source_id)
    if not source or source.topic_id != topic.id:
        raise ValidationAppError("Select a verified source linked to this topic.")
    evidence = ed.evidence(source)

    pref = await db.get(Preferences, user_id) or Preferences(
        user_id=user_id, providers={}, primary="gemini", daily=False
    )

    scene_count = max(3, min(12, round(target_seconds / 6)))
    cat_label = category or "Uttarakhand heritage"
    prompt = (
        f"You are an editorial producer for WANDERING UTTARAKHAND AI Studio. "
        f"Create a complete semi-automated {template} video package in {language} "
        f"(category: {cat_label}, aspect ratio: {aspect_ratio}, ~{target_seconds}s, {scene_count} scenes). "
        f"Use ONLY facts from the verified source notes below. Do NOT invent citations, medical claims, or trail directions. "
        f"Return strict JSON with keys:\n"
        f'- "title": YouTube-optimized title (<= 100 chars)\n'
        f'- "description": YouTube video description\n'
        f'- "instagram_caption": engaging Instagram Reels caption\n'
        f'- "facebook_caption": engaging Facebook Reels/Post caption\n'
        f'- "hashtags": array of relevant hashtags starting with #\n'
        f'- "thumbnail_concept": composition, colors, and bold text overlay idea\n'
        f'- "hindi_narration": complete natural Hindi voiceover script (Devanagari)\n'
        f'- "google_vids_prompt": detailed, ready-to-paste prompt for Google Vids (https://vids.new) specifying {aspect_ratio} aspect ratio, {target_seconds}s pacing, Himalayan forest/ivory visual mood, and scene transitions\n'
        f'- "scenes": array of objects with "narration", "caption", "visual_query" (English stock query), "storyboard_note" (camera/framing), and "seconds" (number).\n\n'
        f"Topic: {topic.title}\n"
        f"Verified notes ({evidence['classification']}): {evidence['content'][:3500]}"
    )

    raw_dict, used_provider = await providers.generate(
        pref, prompt, primary=provider, raw_json=True
    )
    try:
        package = VideoPackageOutput.model_validate(raw_dict)
    except ValidationError:
        raise ValidationAppError(
            "AI provider returned an incomplete video package structure."
        ) from None

    for text_field in (
        package.title,
        package.description,
        package.instagram_caption,
        package.facebook_caption,
        package.thumbnail_concept,
        package.hindi_narration,
        package.google_vids_prompt,
    ):
        if text_field:
            ed.check_text(text_field)
    for sc in package.scenes:
        ed.check_text(sc.narration)
        ed.check_text(sc.caption)

    script_body = "\n\n".join(
        f"[Scene {idx + 1} · {sc.seconds:.0f}s · Visual: {sc.visual_query}]\n"
        f"Storyboard: {sc.storyboard_note or 'Cinematic Himalayan framing'}\n"
        f"Narration: {sc.narration}\nCaption: {sc.caption}"
        for idx, sc in enumerate(package.scenes)
    )
    script = Script(
        topic_id=topic.id,
        title=package.title,
        body=script_body,
        status=ScriptStatus.REVIEW,
    )
    db.add(script)
    await db.flush()

    draft_body = (
        f"YouTube Description:\n{package.description}\n\n"
        f"Instagram Caption:\n{package.instagram_caption}\n\n"
        f"Facebook Caption:\n{package.facebook_caption}\n\n"
        f"Thumbnail Concept:\n{package.thumbnail_concept}\n\n"
        f"Hindi Narration:\n{package.hindi_narration}\n\n"
        f"Google Vids Prompt:\n{package.google_vids_prompt}\n\n"
        f"Hashtags: {' '.join(package.hashtags)}"
    )
    draft = Draft(
        user_id=user_id,
        topic_id=topic.id,
        source_id=source.id,
        task="video_package",
        language=language,
        provider=used_provider,
        heading=package.title,
        body=draft_body,
        snapshot=source.content,
    )
    db.add(draft)
    await db.commit()

    return {
        "script_id": script.id,
        "draft_id": draft.id,
        "provider": used_provider,
        "language": language,
        "template": template,
        "aspect_ratio": aspect_ratio,
        **package.model_dump(),
    }
