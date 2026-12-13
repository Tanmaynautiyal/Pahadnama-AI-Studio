"""APScheduler dispatches clocks. PostgreSQL owns job identities and checkpoints."""

import asyncio
import hashlib
import logging
import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert

from app.core.database import AsyncSessionLocal
from app.core.exceptions import AppError, ValidationAppError
from app.models.automation import Routine, Run
from app.models.enums import UserRole, VideoStatus
from app.models.media_asset import MediaAsset
from app.models.research_source import ResearchSource
from app.models.script import Script
from app.models.user import User
from app.models.video import Video
from app.models.video_media_track import VideoMediaTrack
from app.services import editorial as ed
from app.services import local_voice, production, render

logger = logging.getLogger(__name__)


class Options(BaseModel):
    enabled: bool = False
    timezone: str = "Asia/Kolkata"
    times: list[str] = Field(
        default_factory=lambda: ["07:00"], min_length=1, max_length=12
    )
    categories: list[str] = Field(
        default_factory=lambda: ["culture"], min_length=1, max_length=11
    )
    languages: list[Literal["Hindi", "English"]] = Field(
        default_factory=lambda: ["Hindi", "English"], min_length=1, max_length=2
    )
    seconds: int = Field(30, ge=10, le=180)
    limit: int = Field(2, ge=1, le=12)
    retries: int = Field(2, ge=0, le=3)
    template: Literal["reel", "documentary"] = "reel"
    visuals: list[int] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def check(self):
        try:
            ZoneInfo(self.timezone)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Choose an IANA time zone.") from None
        if not set(self.categories) <= set(ed.CATEGORIES):
            raise ValueError("Invalid Uttarakhand category.")
        if any(not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", t) for t in self.times):
            raise ValueError("Times use HH:MM.")
        for group in [self.times, self.categories, self.languages, self.visuals]:
            if len(set(group)) != len(group):
                raise ValueError("Remove duplicate selections.")
        return self


@asynccontextmanager
async def exclusive(key):
    # Hold a transaction-scoped advisory lock on a dedicated connection.
    async with AsyncSessionLocal() as db, db.begin():
        yield bool(
            await db.scalar(
                text("select pg_try_advisory_xact_lock(:key)"), {"key": key}
            )
        )


async def enabled_user(db, uid):
    user = await db.get(User, uid)
    return bool(
        user and user.is_active and user.role in (UserRole.ADMIN, UserRole.EDITOR)
    )


async def materialize(now):
    async with AsyncSessionLocal() as db:
        for routine in await db.scalars(select(Routine)):
            options = Options.model_validate(routine.options)
            if not options.enabled or not await enabled_user(db, routine.user_id):
                continue
            local = now.astimezone(ZoneInfo(options.timezone))
            day = local.date().isoformat()
            # A slot is one output. Language order is round-robin across categories.
            for slot in range(
                min(options.limit, len(options.times) * len(options.languages))
            ):
                index, lang = divmod(slot, len(options.languages))
                clock = sorted(options.times)[index]
                if clock > local.strftime("%H:%M"):
                    continue
                category = options.categories[
                    (local.toordinal() + index) % len(options.categories)
                ]
                plan = {
                    **options.model_dump(),
                    "subject": category,
                    "language": options.languages[lang],
                    "time": clock,
                }
                await db.execute(
                    insert(Run)
                    .values(
                        user_id=routine.user_id, day=day, slot=slot, plan=plan, due=now
                    )
                    .on_conflict_do_nothing(index_elements=["user_id", "day", "slot"])
                )
        await db.commit()


async def research(subject):
    refs = []
    try:
        async for title, url, published in ed.discover(subject):
            refs.append(
                {
                    "title": title,
                    "url": url,
                    "published": published.isoformat() if published else None,
                }
            )
            if len(refs) == 3:
                break
    except AppError:
        logger.info("Crossref unavailable. Using reviewed records only.")
    return refs


async def script_for(source, plan):
    record = ed.evidence(source)
    hindi = plan["language"] == "Hindi"
    code = "hi-IN" if hindi else "en-IN"
    kind = record["classification"]
    intro = (
        (
            "उत्तराखंड की एक लोककथा।"
            if kind == "folklore"
            else "उत्तराखंड की एक अपुष्ट कहानी।"
            if kind == "uncertain"
            else "उत्तराखंड की एक झलक।"
        )
        if hindi
        else (
            "A folk tale from Uttarakhand."
            if kind == "folklore"
            else "An unconfirmed account from Uttarakhand."
            if kind == "uncertain"
            else "A closer look at Uttarakhand."
        )
    )
    sentences = [
        s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+", source.content) if s.strip()
    ]
    selected = []
    used = 0
    for s in [intro, *sentences[:80]]:
        if len(s) > 180 or bool(re.search(r"[\u0900-\u097f]", s)) != hindi:
            continue
        wav = await asyncio.to_thread(local_voice.encode, code, s)
        seconds = await asyncio.to_thread(wav_seconds, wav)
        if used + seconds > plan["seconds"] - 0.3:
            continue
        selected.append((s, seconds))
        used += seconds
        if used >= plan["seconds"] - 1:
            break
        if len(selected) >= 30:
            break
    if len(selected) < 2:
        return None
    return selected, code


def wav_seconds(data):
    import io
    import wave

    with wave.open(io.BytesIO(data)) as f:
        return (f.getnframes() + f.getframerate() - 1) // f.getframerate()


async def build(db, run):
    cfg = run.plan
    refs = await research(cfg["subject"])
    run.research = refs
    await db.commit()
    sources = list(
        await db.scalars(
            select(ResearchSource)
            .where(
                ResearchSource.verification == "verified",
                ResearchSource.subject == cfg["subject"],
            )
            .order_by(ResearchSource.updated_at.desc())
        )
    )
    for source in sources:
        try:
            result = await script_for(source, cfg)
        except ValidationAppError:
            continue
        if not result:
            continue
        selected, code = result
        body = "\n".join(s for s, _ in selected)
        sig = hashlib.sha256(ed.normalize(body).encode()).hexdigest()
        if await db.scalar(select(Run.id).where(Run.fingerprint == sig)):
            continue
        break
    else:
        raise ValidationAppError(
            "No unused verified notes fit this language and duration. Review new references in Topic Research."
        )
    visuals = list(
        await db.scalars(
            select(MediaAsset)
            .where(MediaAsset.provenance["role"].as_string() == "visual")
            .order_by(MediaAsset.id)
        )
    )
    if cfg["visuals"]:
        visuals = [a for a in visuals if a.id in cfg["visuals"]]
    else:
        visuals = [
            a
            for a in visuals
            if cfg["subject"].lower() in (a.original_filename or "").lower()
        ]
    if not visuals:
        raise ValidationAppError(
            "Select relevant library visuals or tag a file name with the category."
        )
    current = await db.get(
        ResearchSource, source.id, populate_existing=True, with_for_update=True
    )
    if (
        not current
        or current.verification != "verified"
        or current.subject != cfg["subject"]
        or any(s not in current.content for s, _ in selected[1:])
    ):
        raise ValidationAppError("Evidence changed during generation.")
    title = selected[1][0][:110]
    scenes = [
        render.Scene(
            visual=visuals[i % len(visuals)].id, caption=s, seconds=min(60, seconds)
        )
        for i, (s, seconds) in enumerate(selected)
    ]
    script = Script(
        topic_id=source.topic_id, title=title, body=body + "\n\n" + source.url
    )
    db.add(script)
    await db.flush()
    plan = render.Plan(
        title=title,
        template=cfg["template"],
        scenes=scenes,
        language=code,
        script_id=script.id,
        offline=True,
        target_seconds=cfg["seconds"],
    )
    _, spec = await production.prepare(db, plan)
    video = Video(title=title, script_id=script.id, render_spec=spec)
    db.add(video)
    await db.flush()
    for i, s in enumerate(scenes):
        db.add(VideoMediaTrack(video_id=video.id, position=i, media_asset_id=s.visual))
    run.title = title
    run.fingerprint = sig
    run.video_id = video.id
    run.research = [
        {
            "url": source.url,
            "title": source.title,
            "used": True,
            "classification": source.classification,
        },
        *refs,
    ]
    run.state = "rendering"
    run.error = None
    await db.commit()


def failed(run, reason, now):
    run.state = "retry" if run.attempts <= run.plan["retries"] else "failed"
    run.due = now + timedelta(minutes=2**run.attempts)
    run.seen = False
    run.error = reason


async def process(now):
    async with AsyncSessionLocal() as db:
        for run in await db.scalars(select(Run).where(Run.state == "rendering")):
            video = await db.get(Video, run.video_id) if run.video_id else None
            if not video or video.status == VideoStatus.CANCELLED:
                run.state = "cancelled"
            elif video.status == VideoStatus.COMPLETED:
                run.state = "review"
            elif video.status == VideoStatus.FAILED:
                failed(run, video.error_message or "Render failed.", now)
        await db.commit()
        run = await db.scalar(
            select(Run)
            .where(Run.state.in_(["queued", "retry", "building"]), Run.due <= now)
            .order_by(Run.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not run:
            return
        routine = await db.get(Routine, run.user_id)
        if (
            not routine
            or not routine.options["enabled"]
            or not await enabled_user(db, run.user_id)
        ):
            run.state = "cancelled"
            await db.commit()
            return
        if run.state == "building" and run.attempts > run.plan["retries"]:
            failed(run, "Interrupted during generation. Retry budget exhausted.", now)
            await db.commit()
            return
        run.attempts += 1
        run.state = "building"
        await db.commit()
        key = run.id
        try:
            if run.video_id:
                video = await db.get(Video, run.video_id, with_for_update=True)
                if not video:
                    raise ValidationAppError("Render removed.")
                if video.status == VideoStatus.FAILED:
                    video.status = VideoStatus.QUEUED
                    video.progress = 0
                    video.error_message = None
                run.state = "rendering"
                run.error = None
                await db.commit()
            else:
                await build(db, run)
        except Exception as exc:  # noqa: BLE001 - persist failures without exposing credentials
            await db.rollback()
            run = await db.get(Run, key)
            failed(
                run,
                exc.message
                if isinstance(exc, AppError)
                else "Generation failed. Check sources and local speech setup.",
                now,
            )
            await db.commit()


async def tick():
    async with exclusive(-74001) as owner:
        if owner:
            now = datetime.now(UTC)
            await materialize(now)
            await process(now)


async def render_tick():
    async with exclusive(-74002) as owner:
        if not owner:
            return
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(Video)
                .where(
                    Video.status == VideoStatus.RENDERING,
                    Video.render_spec.is_not(None),
                )
                .values(
                    status=VideoStatus.FAILED,
                    error_message="Interrupted before completion. Retry required.",
                )
            )
            await db.commit()
        await production.next_job()
