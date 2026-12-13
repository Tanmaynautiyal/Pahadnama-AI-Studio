import asyncio
import subprocess
import tempfile
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Form, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.dependencies import DB, CurrentUser, Editor, ok
from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.enums import MediaAssetStatus, MediaAssetType
from app.models.enums import VideoStatus as Status
from app.models.media_asset import MediaAsset
from app.models.script import Script
from app.models.video import Video
from app.models.video_media_track import VideoMediaTrack
from app.services import production, render, speech, stock

router = APIRouter(prefix="/production", tags=["Media production"])

import_lock = asyncio.Lock()





@router.get("/config")
async def config(user: CurrentUser):
    return ok(
        {
            "pexels": bool(settings.PEXELS_API_KEY),
            "pixabay": bool(settings.PIXABAY_API_KEY),
            "wikimedia": True,
            "voices": {k: speech.voice(k) for k in ("hi-IN", "en-IN")},
            "templates": render.TEMPLATES,
        }
    )


@router.get("/search")
async def search(
    user: Editor,
    provider: Literal["pexels", "pixabay", "wikimedia"],
    kind: Literal["image", "video"],
    q: str = Query(min_length=2, max_length=80),
    page: int = Query(1, ge=1, le=20),
):
    return ok(await stock.search(provider, kind, q, page))


async def store(db, chunks, name, info):
    total = 0
    with tempfile.NamedTemporaryFile(
        dir=render.root(), delete=False, suffix=".part"
    ) as temp:
        from pathlib import Path

        pending = Path(temp.name)
    try:
        with pending.open("wb") as out:  # noqa: ASYNC230 - writes run off the event loop
            async for chunk in chunks:
                total += len(chunk)
                if total > render.LIMIT:
                    raise ValidationAppError("File exceeds 250 MB.")
                await asyncio.to_thread(out.write, chunk)
        try:
            suffix, kind, seconds = await asyncio.to_thread(
                render.inspect_media, pending
            )
        except (OSError, ValueError, subprocess.TimeoutExpired):
            raise ValidationAppError("Unsupported or damaged media.") from None
        if (
            kind
            not in {
                "visual": ["video", "image"],
                "music": ["audio"],
                "narration": ["audio"],
                "logo": ["image"],
            }[info["role"]]
        ):
            raise ValidationAppError("Media type does not match the selected use.")
        if info.get("kind", kind) != kind:
            raise ValidationAppError("Unexpected provider file.")
        path = render.root() / (uuid4().hex + suffix)
        asset = MediaAsset(
            asset_type=MediaAssetType(kind),
            status=MediaAssetStatus.READY,
            file_path=path.name,
            original_filename=name[:470],
            mime_type=render.MIME[suffix],
            duration_seconds=seconds,
            size_bytes=total,
            provenance=info,
        )
        pending.replace(path)
        try:
            db.add(asset)
            await db.commit()
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return ok(asset.id)
    finally:
        pending.unlink(missing_ok=True)


@router.post("/upload")
async def upload(
    user: Editor,
    db: DB,
    file: UploadFile,
    role: Annotated[Literal["visual", "narration", "music", "logo"], Form()],
    rights: Annotated[str, Form(min_length=3, max_length=400)],
    confirmed: Annotated[bool, Form()],
):
    if not confirmed or not rights.strip():
        raise ValidationAppError("Confirm ownership and record usage rights.")

    async def chunks():
        while chunk := await file.read(1024 * 512):
            yield chunk

    return await store(
        db,
        chunks(),
        file.filename or role,
        {
            "provider": "original",
            "role": role,
            "rights": rights,
            "owner": user.id,
            "attribution": "User supplied · location not independently verified",
        },
    )


class Import(BaseModel):
    cache: str = Field(pattern="^[a-f0-9]{64}$")
    index: int = Field(ge=0, le=11)


@router.post("/import")
async def acquire(payload: Import, user: Editor, db: DB):
    async with import_lock:
        rows = stock.read(payload.cache)
        if not rows or len(rows) <= payload.index:
            raise ValidationAppError("Search again. The preview has expired.")
        row = rows[payload.index]
        info = {k: v for k, v in row.items() if k not in ("file", "preview")}
        info["role"] = "visual"
        existing = await db.scalar(
            select(MediaAsset).where(
                MediaAsset.provenance["provider"].as_string() == row["provider"],
                MediaAsset.provenance["key"].as_string() == row["key"],
                MediaAsset.provenance["kind"].as_string() == row["kind"],
            )
        )
        if existing:
            render.asset_path(existing.file_path)
            return ok(existing.id)
        await db.commit()
        return await stock.download(
            row,
            lambda chunks: store(
                db,
                chunks,
                row["provider"] + " " + row["key"] + " · " + row["author"],
                info,
            ),
        )


@router.get("/media/{key}")
async def media(key: int, user: CurrentUser, db: DB):
    asset = await db.get(MediaAsset, key)
    if not asset or not asset.provenance:
        raise NotFoundError("File unavailable.")
    path = render.asset_path(asset.file_path)
    return FileResponse(path, media_type=render.MIME[path.suffix])


@router.post("/render")
async def queue(plan: render.Plan, user: Editor, db: DB):
    if plan.offline or plan.target_seconds:
        raise ValidationAppError("Reserved automation settings.")
    if not plan.title.strip():
        raise ValidationAppError("Enter a video title.")
    if plan.script_id and not await db.get(Script, plan.script_id):
        raise NotFoundError("Script unavailable.")
    _, record = await production.prepare(db, plan)
    video = Video(title=plan.title, script_id=plan.script_id, render_spec=record)
    db.add(video)
    await db.flush()
    for i, scene in enumerate(plan.scenes):
        db.add(
            VideoMediaTrack(position=i, media_asset_id=scene.visual, video_id=video.id)
        )
    await db.commit()
    return ok(video.id)


@router.post("/jobs/{key}/{action}")
async def control(key: int, action: Literal["cancel", "retry"], user: Editor, db: DB):
    video = await db.get(Video, key, with_for_update=True)
    if not video or not video.render_spec:
        raise NotFoundError("Render unavailable.")
    from sqlalchemy import select

    from app.models.automation import Run

    if action == "retry" and await db.scalar(
        select(Run.id).where(Run.video_id == key, Run.state.in_(["rendering", "retry"]))
    ):
        raise ConflictError("This job is managed by the automation retry policy.")
    if action == "cancel" and video.status in (Status.RENDERING, Status.QUEUED):
        video.status = Status.CANCELLED
    elif action == "retry" and video.status in (Status.CANCELLED, Status.FAILED):
        _, record = await production.prepare(
            db, render.Plan.model_validate(video.render_spec["plan"])
        )
        video.render_spec = record
        video.status = Status.QUEUED
        video.error_message = None
        video.progress = 0
    else:
        raise ConflictError("Job status changed. Refresh the list.")
    await db.commit()
    return ok(True)


@router.get("/jobs/{key}/{part}")
async def file(
    key: int,
    part: Literal["video", "thumbnail", "subtitles"],
    user: CurrentUser,
    db: DB,
):
    video = await db.get(Video, key)
    if (
        not video
        or video.status != Status.COMPLETED
        or not video.render_spec
        or not video.output_path
    ):
        raise NotFoundError("Output unavailable.")
    ext, mime = {
        "video": (".mp4", "video/mp4"),
        "thumbnail": (".jpg", "image/jpeg"),
        "subtitles": (".srt", "application/x-subrip"),
    }[part]
    path = render.asset_path(video.output_path).with_suffix(ext)
    if not path.is_file() or path.is_symlink():
        raise NotFoundError("Output unavailable.")
    return FileResponse(
        path,
        media_type=mime,
        filename=f"pahadnama-{key}{ext}",
        content_disposition_type="inline",
    )
