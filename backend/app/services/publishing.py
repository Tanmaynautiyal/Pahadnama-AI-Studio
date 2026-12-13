"""Official Meta Facebook Login + resumable Reels. No automatic POST replays."""

import asyncio
import hashlib
import re
from datetime import UTC, datetime, timedelta
from typing import Protocol
from urllib.parse import urlencode, urlsplit

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.exceptions import AppError, ConflictError, ValidationAppError
from app.core.security import decrypt_secret
from app.models.automation import Connection, Delivery
from app.models.enums import ScheduledPostStatus as PostStatus
from app.models.scheduled_post import ScheduledPost
from app.models.social_account import SocialAccount
from app.models.video import Video
from app.services.automation import enabled_user, exclusive
from app.services.production import publish_check
from app.services.render import asset_path

SCOPES = {
    "facebook": {"pages_show_list", "pages_manage_posts", "pages_read_engagement"},
    "instagram": {
        "pages_show_list",
        "pages_read_engagement",
        "instagram_basic",
        "instagram_content_publish",
    },
}


def configured():
    u = urlsplit(settings.META_REDIRECT_URI)
    return bool(
        settings.META_REVIEW_CONFIRMED
        and settings.META_APP_ID.isdigit()
        and settings.META_APP_SECRET
        and re.fullmatch(r"v\d+\.\d+", settings.META_GRAPH_VERSION)
        and u.scheme == "https"
        and f"{u.scheme}://{u.netloc}" in settings.cors_origins
        and u.path == "/oauth/meta"
        and not u.query
        and not u.fragment
    )


INSIGHTS = {"facebook":{"pages_manage_engagement","read_insights"},"instagram":{"instagram_manage_insights"}}

def auth_url(platform, state):
    if not configured():
        raise ValidationAppError("Meta integration is disabled or incomplete.")
    params = {
        "client_id": settings.META_APP_ID,
        "redirect_uri": settings.META_REDIRECT_URI,
        "scope": ",".join(sorted(SCOPES[platform] | INSIGHTS[platform])),
        "state": state,
        "response_type": "code",
    }
    return (
        f"https://www.facebook.com/{settings.META_GRAPH_VERSION}/dialog/oauth?"
        + urlencode(params)
    )


def identity(value):
    if not re.fullmatch("[0-9]{1,40}", str(value)):
        raise ValidationAppError("Invalid platform identifier.")
    return str(value)


async def graph(client, path, token=None, post=False, **fields):
    headers = {"Authorization": "Bearer " + token} if token else {}
    url = f"https://graph.facebook.com/{settings.META_GRAPH_VERSION}/{path}"
    result = await client.request(
        "POST" if post else "GET",
        url,
        headers=headers,
        data=fields if post else None,
        params=None if post else fields,
    )
    data = result.json()
    if result.is_error or "error" in data:
        code = data.get("error", {}).get("code", result.status_code)
        raise ValidationAppError(
            f"Meta rejected the request (code {code if isinstance(code, int) else result.status_code}). Check grants and account status."
        )
    return data


async def exchange(c, code):
    keys = {
        "client_id": settings.META_APP_ID,
        "client_secret": settings.META_APP_SECRET,
    }
    short = await graph(
        c,
        "oauth/access_token",
        post=True,
        code=code,
        redirect_uri=settings.META_REDIRECT_URI,
        **keys,
    )
    long = await graph(
        c,
        "oauth/access_token",
        post=True,
        grant_type="fb_exchange_token",
        fb_exchange_token=short["access_token"],
        **keys,
    )
    return long["access_token"], datetime.now(UTC) + timedelta(
        seconds=int(long["expires_in"])
    )


async def validate(c, user_token, page, platform, insights=False):
    grants = await graph(c, "me/permissions", user_token)
    allowed = {v["permission"] for v in grants["data"] if v["status"] == "granted"}
    if not (SCOPES[platform] | (INSIGHTS[platform] if insights else set())) <= allowed:
        raise ValidationAppError("Required permissions missing. Reconnect the account.")
    fields = "id,name,tasks,access_token"
    if platform == "instagram":
        fields += ",instagram_business_account{id,username}"
    pages = await graph(c, "me/accounts", user_token, fields=fields, limit=100)
    selected = next((v for v in pages["data"] if v["id"] == page), None)
    if not selected or "CREATE_CONTENT" not in selected.get("tasks", []):
        raise ValidationAppError("Page unavailable or CREATE_CONTENT task missing.")
    if insights and platform=="facebook" and "ANALYZE" not in selected.get("tasks",[]):
        raise ValidationAppError("Page analytics access required.")
    if platform == "instagram":
        ig = selected.get("instagram_business_account")
        if not ig:
            raise ValidationAppError("No linked professional Instagram account.")
        return identity(ig["id"]), ig["username"], user_token
    return identity(selected["id"]), selected["name"], selected["access_token"]


async def refresh(c, account, link, *, insights=False):
    # Facebook Login does not issue a standard refresh token. Obtain a fresh Page
    # grant from the long-lived user authorization or require interactive renewal.
    if (
        not configured()
        or not link
        or not account.is_active
        or link.expires <= datetime.now(UTC)
    ):
        raise ValidationAppError(
            "Authorization unavailable. Reconnect before publishing."
        )
    user_token = decrypt_secret(
        link.encrypted,
        error_message="Authorization unavailable. Reconnect before publishing.",
    )
    external, _, access = await validate(
        c, user_token, link.page, account.platform.value, insights
    )
    if external != account.external_account_id:
        raise ConflictError("Connected account changed.")
    return access


async def blocks(path):
    with path.open("rb") as file:
        while chunk := await asyncio.to_thread(file.read, 1024 * 1024):
            yield chunk


async def upload(c, url, token, path):
    target = urlsplit(url)
    if (
        target.scheme != "https"
        or target.netloc != "rupload.facebook.com"
        or not target.path.startswith(("/ig-api-upload/", "/video-upload/"))
    ):
        raise ValidationAppError("Unexpected upload destination.")
    size = str(path.stat().st_size)
    response = await c.post(
        url,
        content=blocks(path),
        headers={
            "Content-Type": "application/octet-stream",
            "Content-Length": size,
            "Authorization": "OAuth " + token,
            "offset": "0",
            "file_size": size,
        },
    )
    if response.is_error or response.json().get("success") is not True:
        raise ValidationAppError("Meta did not confirm the file transfer.")


class Publisher(Protocol):
    async def start(self, c, access, target, meta) -> tuple[str, str]: ...
    async def ready(self, c, access, container) -> bool: ...
    async def finish(self, c, access, target, container, meta) -> str: ...
    async def confirm(self, c, access, remote) -> str | None: ...


class Instagram:
    async def start(self, c, access, target, meta):
        r = await graph(
            c,
            target + "/media",
            access,
            True,
            media_type="REELS",
            upload_type="resumable",
            caption=meta["caption"],
            thumb_offset=meta["cover_ms"],
            share_to_feed="true",
        )
        return identity(r["id"]), r["uri"]

    async def ready(self, c, access, container):
        status = (await graph(c, container, access, fields="status_code"))[
            "status_code"
        ]
        if status in ("ERROR", "EXPIRED"):
            raise ValidationAppError("Instagram could not process the reel.")
        return status == "FINISHED"

    async def finish(self, c, access, target, container, meta):
        result = await graph(
            c, target + "/media_publish", access, True, creation_id=container
        )
        return identity(result["id"])

    async def confirm(self, c, access, remote):
        return (await graph(c, remote, access, fields="permalink")).get("permalink")


class Facebook:
    async def start(self, c, access, target, meta):
        r = await graph(c, target + "/video_reels", access, True, upload_phase="start")
        return identity(r["video_id"]), r["upload_url"]

    async def ready(self, c, access, container):
        status = (await graph(c, container, access, fields="status"))["status"]
        if status.get("video_status") in ("error", "expired"):
            raise ValidationAppError("Facebook processing failed.")
        return status.get("video_status") == "ready" or status.get(
            "uploading_phase", {}
        ).get("status") in ("completed", "complete")

    async def finish(self, c, access, target, container, meta):
        result = await graph(
            c,
            target + "/video_reels",
            access,
            True,
            upload_phase="finish",
            video_id=container,
            video_state="PUBLISHED",
            description=meta["caption"],
            title=meta["title"],
            is_ai_generated=str(meta["synthetic"]).lower(),
        )
        if result.get("success") is not True:
            raise ValidationAppError("Facebook did not confirm submission.")
        return container

    async def confirm(self, c, access, remote):
        result = await graph(c, remote, access, fields="status,permalink_url")
        phase = result["status"].get("publishing_phase", {})
        if phase.get("status") == "error":
            raise ValidationAppError("Facebook publication failed.")
        if (
            phase.get("status") not in ("complete", "completed")
            or phase.get("publish_status") != "published"
        ):
            return None
        link = result.get("permalink_url")
        return (
            "https://www.facebook.com" + link if link and link.startswith("/") else link
        )


PROVIDERS: dict[str, Publisher] = {"facebook": Facebook(), "instagram": Instagram()}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


async def step(db, d, p):
    account = await db.get(SocialAccount, p.social_account_id)
    if (
        not account
        or account.user_id != d.user_id
        or not await enabled_user(db, d.user_id)
    ):
        raise ConflictError("Account ownership or editor access changed.")
    meta = d.metadata_snapshot
    if (
        account.external_account_id != meta["target"]
        or account.platform.value != meta["platform"]
        or p.caption != meta["caption"]
        or p.video_id != meta["video_id"]
        or p.scheduled_for != datetime.fromisoformat(meta["due"])
    ):
        raise ConflictError("Approval no longer matches the post.")
    service = PROVIDERS[meta["platform"]]
    await publish_check(db, p.video_id)
    video = await db.get(Video, p.video_id)
    path = asset_path(video.output_path)
    async with httpx.AsyncClient(timeout=180, follow_redirects=False) as c:
        access = await refresh(c, account, await db.get(Connection, account.id))
        if d.state == "approved":
            if datetime.now(UTC) - p.scheduled_for > timedelta(hours=1):
                raise ConflictError(
                    "Delivery missed its one-hour grace window. Review again."
                )
            if await asyncio.to_thread(digest, path) != d.file_digest:
                raise ConflictError("Video changed after approval.")
            p.status = PostStatus.PUBLISHING
            d.state = "uploading"
            await db.commit()
            d.container_id, url = await service.start(c, access, meta["target"], meta)
            await db.commit()
            await upload(c, url, access, path)
            d.state = "processing"
            await db.commit()
            return
        if d.state == "processing":
            if not await service.ready(c, access, d.container_id):
                if datetime.now(UTC) - d.updated_at > timedelta(hours=2):
                    raise ValidationAppError("Processing timeout.")
                return
            d.state = "submitting"
            await db.commit()
            d.remote_id = await service.finish(
                c, access, meta["target"], d.container_id, meta
            )
            d.state = "confirming"
            await db.commit()
            return
        if d.state == "confirming":
            url = await service.confirm(c, access, d.remote_id)
            if not url:
                if datetime.now(UTC) - d.updated_at > timedelta(hours=2):
                    raise ValidationAppError("Awaiting remote confirmation too long.")
                return
            parsed = urlsplit(url)
            if parsed.scheme != "https" or parsed.hostname not in (
                "www.instagram.com",
                "instagram.com",
                "www.facebook.com",
                "facebook.com",
            ):
                raise ValidationAppError("Unexpected permalink. Check the platform.")
            p.external_post_url = url
            p.published_at = datetime.now(UTC)
            p.status = PostStatus.PUBLISHED
            d.state = "published"
            await db.commit()
            return
        raise ConflictError(
            "Interrupted external request. Reconcile on the platform before taking action."
        )


async def tick():
    async with exclusive(-74003) as owner:
        if not owner:
            return
        async with AsyncSessionLocal() as db:
            ids = list(
                await db.scalars(
                    select(Delivery.id)
                    .join(ScheduledPost)
                    .where(
                        Delivery.state.in_(
                            [
                                "approved",
                                "uploading",
                                "processing",
                                "submitting",
                                "confirming",
                            ]
                        ),
                        ScheduledPost.scheduled_for <= datetime.now(UTC),
                    )
                    .order_by(Delivery.id)
                )
            )
        for key in ids:
            async with AsyncSessionLocal() as db:
                d = await db.get(Delivery, key, with_for_update=True)
                p = await db.get(ScheduledPost, d.post_id, with_for_update=True)
                if d.state == "cancelled":
                    continue
                try:
                    await step(db, d, p)
                except Exception as exc:  # noqa: BLE001 - hold ambiguous writes instead of resending
                    await db.rollback()
                    d = await db.get(Delivery, key)
                    p = await db.get(ScheduledPost, d.post_id)
                    p.error_message = (
                        exc.message
                        if isinstance(exc, AppError)
                        else "Provider response unavailable. Verify externally before any further action."
                    )
                    p.status = PostStatus.FAILED
                    if d.state == "approved":
                        d.fingerprint = "not-sent:" + str(d.id)
                    d.state = (
                        "reconcile"
                        if d.state in ("uploading", "submitting", "confirming")
                        else "failed"
                    )
                    d.seen = False
                    await db.commit()
