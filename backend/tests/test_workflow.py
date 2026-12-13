import asyncio
import io
from datetime import UTC, datetime, timedelta

import pytest
from PIL import Image
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.automation import Connection, Delivery, Run
from app.models.enums import SocialPlatform
from app.models.social_account import SocialAccount
from app.models.video import Video
from app.services import automation as auto
from app.services import publishing as pub

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("db_available")]


async def test_schedule_and_approval(
    client, api_prefix, editor_headers, monkeypatch, tmp_path
):
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "OFFLINE_VOICE_RIGHTS", "test-only")

    async def post(path, data, status=200):
        result = await client.post(api_prefix + path, json=data, headers=editor_headers)
        assert result.status_code == status, result.text
        return result.json().get("data")

    image = io.BytesIO()
    Image.new("RGB", (640, 480), "green").save(image, format="PNG")
    upload = await client.post(
        api_prefix + "/production/upload",
        headers=editor_headers,
        files={"file": ("villages.png", image.getvalue())},
        data={"role": "visual", "rights": "Original test", "confirmed": "true"},
    )
    assert upload.status_code == 200
    topic = await post("/topics", {"title": "Uttarakhand villages"}, 201)
    source = await post(
        "/research-sources",
        {
            "topic_id": topic["id"],
            "title": "Archive",
            "url": "https://uttarakhand.gov.in/",
        },
        201,
    )
    await post(
        "/ai/sources/" + str(source["id"]),
        {
            "subject": "villages",
            "notes": "Uttarakhand villages in the hills.",
            "classification": "folklore",
            "verified": True,
        },
    )
    await post(
        "/workflow/schedule",
        {
            "enabled": True,
            "times": ["07:00"],
            "categories": ["villages"],
            "languages": ["English", "Hindi"],
            "seconds": 10,
            "limit": 1,
        },
    )
    now = datetime(2026, 12, 13, 1, 30, tzinfo=UTC)
    await auto.materialize(now - timedelta(minutes=1))
    async with AsyncSessionLocal() as db:
        assert not await db.scalar(select(Run))
    await asyncio.gather(auto.materialize(now), auto.materialize(now))
    async with auto.exclusive(-74001) as owner, auto.exclusive(-74001) as other:
        assert owner and not other

    async def no_network(subject):
        return []

    monkeypatch.setattr(auto, "research", no_network)
    await auto.process(now)
    async with AsyncSessionLocal() as db:
        runs = list(await db.scalars(select(Run)))
        assert len(runs) == 1 and runs[0].state == "rendering", runs[0].error
        uid = runs[0].user_id
        vid = runs[0].video_id
    await auto.render_tick()
    await auto.process(now)
    async with AsyncSessionLocal() as db:
        run = await db.scalar(select(Run))
        assert run.state == "review", run.error
        assert (await db.get(Video, vid)).duration_seconds == 10
        assert not await db.scalar(select(Delivery))
        account = SocialAccount(
            user_id=uid,
            account_name="Local test",
            external_account_id="123",
            platform=SocialPlatform.INSTAGRAM,
        )
        db.add(account)
        await db.flush()
        db.add(
            Connection(
                account_id=account.id,
                encrypted="invalid",
                page="321",
                expires=datetime.now(UTC) + timedelta(days=2),
            )
        )
        await db.commit()
    monkeypatch.setattr(pub, "configured", lambda: True)
    approval = {
        "approved": True,
        "account_id": account.id,
        "video_id": vid,
        "title": "Draft",
        "caption": "Reviewed",
        "audience": "public",
        "due": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
    }
    await post("/workflow/approve", {**approval, "approved": False}, 422)
    await post("/workflow/approve", approval)
    await post("/workflow/approve", approval, 409)
    await pub.tick()
    async with AsyncSessionLocal() as db:
        delivery = await db.scalar(select(Delivery))
        assert delivery.state == "approved" and not delivery.remote_id
    await post("/workflow/cancel/" + str(delivery.id), {})
    await post("/workflow/callback", {"code": "invalid", "state": "x" * 40}, 409)
    await post("/scheduled-posts", {}, 405)


async def test_limits():
    run = Run(plan={"retries": 1}, attempts=1)
    now = datetime.now(UTC)
    auto.failed(run, "Offline", now)
    assert run.state == "retry" and run.due > now
    run.attempts += 1
    auto.failed(run, "Offline", now)
    assert run.state == "failed"
    for language, value in [
        ("hi-IN", "उत्तराखंड की एक झलक।"),
        ("en-IN", "Himalayan villages."),
    ]:
        assert auto.wav_seconds(auto.local_voice.encode(language, value)) > 0
