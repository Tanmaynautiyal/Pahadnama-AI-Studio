import io

import pytest
from PIL import Image

from app.core.config import settings
from app.services import production, stock

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("db_available")]


async def test_queue(client, api_prefix, editor_headers, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    path = api_prefix + "/production"
    data = {"role": "visual", "rights": "Original test image", "confirmed": "true"}
    image = io.BytesIO()
    Image.new("RGB", (720, 480), "green").save(image, format="PNG")

    async def upload(content):
        return await client.post(
            path + "/upload",
            files={"file": ("test.png", content)},
            data=data,
            headers=editor_headers,
        )

    assert (await upload(b"invalid")).status_code == 422
    asset = (await upload(image.getvalue())).json()["data"]
    plan = {
        "title": "Test",
        "template": "reel",
        "scenes": [{"visual": asset, "caption": "Uttarakhand", "seconds": 1}],
    }
    result = await client.post(path + "/render", json=plan, headers=editor_headers)
    assert result.status_code == 200, result.text
    key = result.json()["data"]
    job = path + "/jobs/" + str(key)
    assert (
        await client.post(job + "/cancel", headers=editor_headers)
    ).status_code == 200
    assert not await production.next_job()
    assert (
        await client.post(job + "/retry", headers=editor_headers)
    ).status_code == 200

    async def fail(*args):
        raise production.ValidationAppError("Invalid clip")

    with monkeypatch.context() as patch:
        patch.setattr(production.render, "render", fail)
        assert await production.next_job()
    detail = (
        await client.get(api_prefix + "/videos/" + str(key), headers=editor_headers)
    ).json()["data"]
    assert detail["status"] == "failed" and detail["error_message"] == "Invalid clip"
    assert (
        await client.post(job + "/retry", headers=editor_headers)
    ).status_code == 200
    assert await production.next_job()
    response = await client.get(job + "/video", headers=editor_headers)
    assert response.status_code == 200 and response.content[4:8] == b"ftyp"
    assert (
        await client.get(job + "/thumbnail", headers=editor_headers)
    ).content.startswith(b"\xff\xd8")
    assert (
        "Uttarakhand"
        in (await client.get(job + "/subtitles", headers=editor_headers)).text
    )
    assert (await client.get(job + "/video")).status_code == 401
    assert not list(tmp_path.glob("job-*"))
    assert not production.can_publish(
        {"voice": {"name": "Unavailable", "language": "hi-IN", "commercial": False}}
    )


async def test_stock_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    monkeypatch.setattr(settings, "PIXABAY_API_KEY", "testing")

    class Stub:
        calls = 0

        async def find(self, c, q, kind, page):
            self.calls += 1
            return [
                stock.item(
                    "pixabay",
                    kind,
                    1,
                    "Author",
                    "https://pixabay.com/videos/1",
                    "https://cdn.pixabay.com/1.jpg",
                    url,
                )
                for url in [
                    "https://cdn.pixabay.com/1.mp4",
                    "https://untrusted.example/2",
                ]
            ]

    provider = Stub()
    monkeypatch.setitem(stock.PROVIDERS, "pixabay", provider)
    for _ in range(2):
        found = await stock.search("pixabay", "video", "Uttarakhand", 1)
        assert len(found["results"]) == 1 and "file" not in found["results"][0]
    assert provider.calls == 1
