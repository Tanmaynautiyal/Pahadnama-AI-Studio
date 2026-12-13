import asyncio
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal

import httpx
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, FutureDatetime, HttpUrl
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import DB, CurrentUser, Editor, ok
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.security import encrypt_secret
from app.models.automation import Connection, Consent, Delivery, Routine, Run
from app.models.enums import ScheduledPostStatus as Status
from app.models.enums import SocialPlatform
from app.models.scheduled_post import ScheduledPost
from app.models.social_account import SocialAccount
from app.models.video import Video
from app.services import publishing as pub
from app.services.automation import Options
from app.services.editorial import CATEGORIES
from app.services.production import publish_check
from app.services.render import asset_path

router = APIRouter(prefix="/workflow", tags=["Workflow"])


@router.get("/overview")
async def overview(user: CurrentUser, db: DB, page: int = Query(1, ge=1)):
    rule = await db.get(Routine, user.id)
    accounts = await db.scalars(
        select(SocialAccount).join(Connection).where(SocialAccount.user_id == user.id)
    )
    rows = await db.scalars(
        select(Run)
        .where(Run.user_id == user.id)
        .order_by(Run.id.desc())
        .offset((page - 1) * 15)
        .limit(16)
    )
    deliveries = await db.execute(
        select(Delivery, ScheduledPost)
        .join(ScheduledPost)
        .where(Delivery.user_id == user.id)
        .order_by(Delivery.id.desc())
        .limit(100)
    )
    return ok(
        {
            "options": rule.options if rule else Options().model_dump(),
            "categories": CATEGORIES,
            "meta": pub.configured(),
            "accounts": [
                {
                    "id": a.id,
                    "platform": a.platform.value,
                    "name": a.account_name,
                    "expires": a.token_expires_at,
                }
                for a in accounts
            ],
            "runs": [
                {
                    k: getattr(r, k)
                    for k in (
                        "id",
                        "day",
                        "plan",
                        "title",
                        "state",
                        "video_id",
                        "attempts",
                        "research",
                        "error",
                        "seen",
                        "due",
                    )
                }
                for r in rows
            ],
            "deliveries": [
                {
                    "id": d.id,
                    "state": d.state,
                    "seen": d.seen,
                    "details": d.metadata_snapshot,
                    "error": p.error_message,
                    "remote": d.remote_id,
                    "container": d.container_id,
                    "published": p.published_at,
                    "url": p.external_post_url,
                }
                for d, p in deliveries
            ],
        }
    )


@router.post("/schedule")
async def schedule(options: Options, user: Editor, db: DB):
    await db.merge(Routine(user_id=user.id, options=options.model_dump()))
    await db.commit()
    return ok(True)


@router.post("/seen")
async def seen(user: CurrentUser, db: DB):
    from sqlalchemy import update

    for model in (Run, Delivery):
        await db.execute(
            update(model)
            .where(model.user_id == user.id, model.seen.is_(False))
            .values(seen=True)
        )
    await db.commit()
    return ok(True)


class Start(BaseModel):
    platform: Literal["instagram", "facebook"]
    page: str = Field(pattern="^[0-9]{1,40}$")


@router.post("/connect")
async def connect(payload: Start, user: Editor, db: DB):
    state = secrets.token_urlsafe(40)
    url = pub.auth_url(payload.platform, state)
    await db.execute(delete(Consent).where(Consent.expires <= datetime.now(UTC)))
    db.add(
        Consent(
            user_id=user.id,
            page=payload.page,
            platform=payload.platform,
            digest=hashlib.sha256(state.encode()).hexdigest(),
            expires=datetime.now(UTC) + timedelta(minutes=10),
        )
    )
    await db.commit()
    return ok(url)


class Callback(BaseModel):
    code: str = Field(min_length=1, max_length=4096)
    state: str = Field(min_length=32, max_length=100)


@router.post("/callback")
async def callback(payload: Callback, user: Editor, db: DB):
    if not pub.configured():
        raise ValidationAppError("Meta is not enabled.")
    consent = await db.scalar(
        delete(Consent)
        .where(
            Consent.digest == hashlib.sha256(payload.state.encode()).hexdigest(),
            Consent.expires > datetime.now(UTC),
            Consent.user_id == user.id,
        )
        .returning(Consent)
    )
    if not consent:
        raise ConflictError("This authorization expired or was already used.")
    await db.commit()
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            token, expires = await pub.exchange(client, payload.code)
            target, name, _ = await pub.validate(
                client, token, consent.page, consent.platform
            )
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise ValidationAppError("Meta could not confirm the authorization.") from None
    platform = SocialPlatform(consent.platform)
    account = await db.scalar(
        select(SocialAccount).where(
            SocialAccount.user_id == user.id,
            SocialAccount.platform == platform,
            SocialAccount.external_account_id == target,
        )
    )
    if not account:
        account = SocialAccount(
            user_id=user.id, platform=platform, external_account_id=target
        )
        db.add(account)
    account.account_name = name
    account.is_active = True
    account.token_expires_at = expires
    await db.flush()
    await db.merge(
        Connection(
            account_id=account.id,
            page=consent.page,
            expires=expires,
            encrypted=encrypt_secret(token),
        )
    )
    await db.commit()
    return ok(name)


@router.delete("/accounts/{key}")
async def disconnect(key: int, user: Editor, db: DB):
    account = await db.get(SocialAccount, key, with_for_update=True)
    if not account or account.user_id != user.id:
        raise NotFoundError("Account missing.")
    if await db.scalar(
        select(ScheduledPost.id).where(
            ScheduledPost.social_account_id == key,
            ScheduledPost.status.in_([Status.SCHEDULED, Status.PUBLISHING]),
        )
    ):
        raise ConflictError("Cancel pending deliveries first.")
    await db.execute(delete(Connection).where(Connection.account_id == key))
    account.is_active = False
    await db.commit()
    return ok(True)


class Approval(BaseModel):
    video_id: int
    account_id: int
    due: FutureDatetime
    caption: str = Field(min_length=1, max_length=2200)
    title: str = Field(min_length=1, max_length=100)
    cover_ms: int = Field(0, ge=0)
    approved: Literal[True]
    audience: Literal["public"]
    synthetic: bool = False


@router.post("/approve")
async def approve(payload: Approval, user: Editor, db: DB):
    if not pub.configured():
        raise ValidationAppError("Meta access is not enabled.")
    a = await db.get(SocialAccount, payload.account_id, with_for_update=True)
    link = await db.get(Connection, payload.account_id)
    if payload.due.tzinfo is None:
        raise ValidationAppError("Include an explicit time zone.")
    if (
        not a
        or not a.is_active
        or a.user_id != user.id
        or not link
        or link.expires <= payload.due
    ):
        raise ValidationAppError(
            "A connected account with authorization valid through delivery is required."
        )
    await publish_check(db, payload.video_id)
    video = await db.get(Video, payload.video_id, with_for_update=True)
    if (
        video.render_spec["plan"]["template"] not in ("reel", "short")
        or not 3 <= video.duration_seconds <= 90
    ):
        raise ValidationAppError(
            "Use a 3–90 second vertical reel for this publishing workflow."
        )
    if (
        payload.cover_ms >= video.duration_seconds * 1000
        or not payload.caption.strip()
        or not payload.title.strip()
    ):
        raise ValidationAppError("Check caption, title and cover time.")
    if payload.caption.count("#") > 30 or payload.caption.count("@") > 20:
        raise ValidationAppError("Reduce tags and mentions.")
    checksum = await asyncio.to_thread(pub.digest, asset_path(video.output_path))
    post = ScheduledPost(
        video_id=video.id,
        social_account_id=a.id,
        caption=payload.caption,
        status=Status.SCHEDULED,
        scheduled_for=payload.due,
    )
    db.add(post)
    await db.flush()
    platform = a.platform.value
    key = hashlib.sha256(
        f"{platform}/{a.external_account_id}/{checksum}".encode()
    ).hexdigest()
    details = {
        **payload.model_dump(mode="json"),
        "platform": platform,
        "target": a.external_account_id,
        "name": a.account_name,
    }
    db.add(
        Delivery(
            post_id=post.id,
            user_id=user.id,
            file_digest=checksum,
            fingerprint=key,
            metadata_snapshot=details,
        )
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ConflictError(
            "This exact video already has a delivery for that destination."
        ) from None
    return ok(post.id)


@router.post("/cancel/{key}")
async def cancel(key: int, user: Editor, db: DB):
    delivery = await db.get(Delivery, key, with_for_update=True)
    if not delivery or delivery.user_id != user.id or delivery.state != "approved":
        raise ConflictError("This delivery cannot be cancelled.")
    post = await db.get(ScheduledPost, delivery.post_id)
    delivery.state = "cancelled"
    delivery.fingerprint = "cancelled:" + str(delivery.id)
    post.status = Status.DRAFT
    await db.commit()
    return ok(True)


MANUAL_PUBLISH_LINKS = {
    "youtube": "https://studio.youtube.com/",
    "instagram": "https://www.instagram.com/",
    "facebook": "https://business.facebook.com/latest/composer",
    "x": "https://x.com/compose/post",
}


class ManualPostCreate(BaseModel):
    video_id: int
    platform: Literal["youtube", "instagram", "facebook", "x"]
    caption: str = Field(min_length=1, max_length=2200)
    status: Literal["draft", "scheduled", "published"] = "draft"
    scheduled_for: datetime | None = None
    external_post_url: HttpUrl | None = None


class ManualPostUpdate(BaseModel):
    status: Literal["draft", "scheduled", "published"] | None = None
    caption: str | None = Field(default=None, min_length=1, max_length=2200)
    scheduled_for: datetime | None = None
    external_post_url: HttpUrl | None = None


@router.get("/manual-posts")
async def list_manual_posts(user: CurrentUser, db: DB):
    rows = await db.execute(
        select(ScheduledPost, Video, SocialAccount)
        .join(Video, ScheduledPost.video_id == Video.id)
        .join(SocialAccount, ScheduledPost.social_account_id == SocialAccount.id)
        .order_by(ScheduledPost.id.desc())
        .limit(100)
    )
    return ok(
        {
            "links": MANUAL_PUBLISH_LINKS,
            "posts": [
                {
                    "id": p.id,
                    "video_id": v.id,
                    "video_title": v.title,
                    "platform": a.platform.value,
                    "account_name": a.account_name,
                    "caption": p.caption,
                    "status": p.status.value,
                    "scheduled_for": p.scheduled_for.isoformat()
                    if p.scheduled_for
                    else None,
                    "published_at": p.published_at.isoformat()
                    if p.published_at
                    else None,
                    "external_post_url": p.external_post_url,
                }
                for p, v, a in rows
            ],
        }
    )


@router.post("/manual-posts", status_code=201)
async def create_manual_post(payload: ManualPostCreate, user: Editor, db: DB):
    video = await db.get(Video, payload.video_id)
    if not video:
        raise NotFoundError("Video not found.")
    platform_enum = SocialPlatform(payload.platform)
    account = await db.scalar(
        select(SocialAccount).where(
            SocialAccount.user_id == user.id,
            SocialAccount.platform == platform_enum,
        )
    )
    if not account:
        account = SocialAccount(
            user_id=user.id,
            platform=platform_enum,
            account_name=f"Wandering Uttarakhand ({payload.platform})",
            external_account_id=f"manual-{user.id}-{payload.platform}",
            is_active=True,
        )
        db.add(account)
        await db.flush()

    now = datetime.now(UTC)
    post = ScheduledPost(
        video_id=video.id,
        social_account_id=account.id,
        caption=payload.caption.strip(),
        status=Status(payload.status),
        scheduled_for=payload.scheduled_for or now,
        published_at=now if payload.status == "published" else None,
        external_post_url=str(payload.external_post_url)
        if payload.external_post_url
        else None,
    )
    db.add(post)
    await db.commit()
    await db.refresh(post)
    return ok({"id": post.id, "status": post.status.value})


@router.patch("/manual-posts/{post_id}")
async def update_manual_post(
    post_id: int, payload: ManualPostUpdate, user: Editor, db: DB
):
    post = await db.get(ScheduledPost, post_id, with_for_update=True)
    if not post:
        raise NotFoundError("Post not found.")
    if payload.caption is not None:
        post.caption = payload.caption.strip()
    if payload.scheduled_for is not None:
        post.scheduled_for = payload.scheduled_for
    if payload.external_post_url is not None:
        post.external_post_url = str(payload.external_post_url)
    if payload.status is not None:
        post.status = Status(payload.status)
        if payload.status == "published" and not post.published_at:
            post.published_at = datetime.now(UTC)
    await db.commit()
    return ok({"id": post.id, "status": post.status.value})
