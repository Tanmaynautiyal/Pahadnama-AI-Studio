"""Durable, single-worker queue for the local studio."""

import asyncio
import logging
from contextlib import suppress

from sqlalchemy import select, update

from app.core.database import AsyncSessionLocal
from app.core.exceptions import ConflictError, ValidationAppError
from app.models.enums import VideoStatus as Status
from app.models.media_asset import MediaAsset
from app.models.video import Video
from app.services import render, speech

logger = logging.getLogger(__name__)


def roles(plan):
    for scene in plan.scenes:
        yield scene.visual, "visual"
        if scene.narration is not None:
            yield scene.narration, "narration"
    if plan.logo is not None:
        yield plan.logo, "logo"
    if plan.music is not None:
        yield plan.music, "music"


async def prepare(db, plan):
    assets = {}
    credits = {}
    selected = (
        (
            speech.offline_voice(plan.language)
            if plan.offline
            else speech.voice(plan.language)
        )
        if plan.language
        else None
    )
    if any(s.narration and not s.caption.strip() for s in plan.scenes):
        raise ValidationAppError("Supply the transcript for each narration clip.")
    if plan.language and not selected:
        raise ValidationAppError("Configure a voice for this language first.")
    if plan.language and any(not s.caption.strip() for s in plan.scenes):
        raise ValidationAppError("Supply a caption for each spoken scene.")
    if plan.language and not any(
        s.caption.strip() and not s.narration for s in plan.scenes
    ):
        raise ValidationAppError("Enter text in a scene without recorded narration.")
    for key, role in roles(plan):
        asset = await db.get(MediaAsset, key)
        if not asset or not asset.provenance or asset.provenance["role"] != role:
            raise ValidationAppError("Choose managed media with the correct role.")
        info = asset.provenance
        if role == "music" and not info.get("rights"):
            raise ValidationAppError("Music requires a license reference.")
        assets[key] = (
            render.asset_path(asset.file_path),
            asset.duration_seconds,
            info["provider"] if info["provider"] != "original" else None,
        )
        credits[str(key)] = info
    return assets, {"plan": plan.model_dump(), "credits": credits, "voice": selected}


def can_publish(spec):
    if not spec:
        return False
    voice = spec.get("voice")
    return not voice or (
        voice["commercial"]
        and voice
        == (
            speech.offline_voice(voice["language"])
            if voice["provider"] == "offline"
            else speech.voice(voice["language"])
        )
    )


async def publish_check(db, video_id):
    video = await db.get(Video, video_id)
    if (
        not video
        or video.status != Status.COMPLETED
        or not can_publish(video.render_spec)
    ):
        raise ValidationAppError(
            "A completed render with cleared narration and media rights is required."
        )


async def execute(video_id, record):
    plan = render.Plan.model_validate(record["plan"])
    async with AsyncSessionLocal() as db:
        assets, now = await prepare(db, plan)
        if record != now:
            raise ConflictError(
                "Media or rights configuration changed. Create a new render."
            )

    async def progress(value):
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                update(Video)
                .where(Video.id == video_id, Video.status == Status.RENDERING)
                .values(progress=value)
            )
            await db.commit()
            if not result.rowcount:
                raise asyncio.CancelledError()

    name, duration = await render.render(plan, assets, record["voice"], progress)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            update(Video)
            .where(Video.id == video_id, Video.status == Status.RENDERING)
            .values(
                progress=100,
                status=Status.COMPLETED,
                output_path=name,
                duration_seconds=duration,
            )
        )
        await db.commit()
        if not result.rowcount:
            remove_output(name)


def remove_output(name):
    if name:
        try:
            path = render.asset_path(name)
        except ValidationAppError:
            return
        for suffix in (".mp4", ".jpg", ".srt"):
            path.with_suffix(suffix).unlink(missing_ok=True)


async def next_job():
    async with AsyncSessionLocal() as db:
        item = await db.scalar(
            select(Video)
            .where(Video.status == Status.QUEUED, Video.render_spec.is_not(None))
            .order_by(Video.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not item:
            return False
        item.status = Status.RENDERING
        item.progress = 1
        await db.commit()
        key, spec = item.id, item.render_spec
    task = asyncio.create_task(execute(key, spec))
    try:
        while not task.done():
            await asyncio.wait([task], timeout=0.5)
            if task.done():
                break
            async with AsyncSessionLocal() as db:
                if (
                    await db.scalar(select(Video.status).where(Video.id == key))
                    != Status.RENDERING
                ):
                    task.cancel()
                    break
        if not task.cancelled():
            await task
    except asyncio.CancelledError:
        if asyncio.current_task().cancelling():
            raise
    except Exception as exc:  # noqa: BLE001 - isolate a failed render
        logger.warning("Video %s failed (%s)", key, type(exc).__name__)
        message = (
            exc.message
            if isinstance(exc, (ValidationAppError, ConflictError))
            else "Rendering failed. Check the media files and available storage."
        )
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(Video)
                .where(Video.id == key, Video.status == Status.RENDERING)
                .values(status=Status.FAILED, error_message=message)
            )
            await db.commit()
    finally:
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
    return True
