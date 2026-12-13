import httpx
import pytest
from cryptography.fernet import Fernet

from app.core.config import settings
from app.core.exceptions import ValidationAppError
from app.services import editorial as ed
from app.services import providers as p


def test_policy():
    assert not p.OpenRouter.free(
        {"id": "vendor/paid", "pricing": {"prompt": "0", "completion": "0"}}
    )
    assert not p.OpenRouter.free(
        {"id": "vendor/m:free", "pricing": {"prompt": "0", "completion": "1"}}
    )
    assert p.OpenRouter.free(
        {"id": "vendor/m:free", "pricing": {"prompt": "0", "completion": "0"}}
    )
    assert not ed.permitted("https://doi.org.evil.org/10.1234/abc")
    assert ed.permitted("https://uttarakhand.gov.in/")
    assert ed.normalize(" Uttarakhand: वन!") == ed.normalize("uttarakhand वन")
    for text in [
        "cures diabetes",
        "follow the shortcut",
        "https://example.org",
        "दवा",
        "बिना गाइड",
    ]:
        with pytest.raises(ValidationAppError):
            ed.check_text(text)


@pytest.mark.asyncio
@pytest.mark.usefixtures("db_available")
async def test_editorial(client, api_prefix, editor_headers, monkeypatch):
    monkeypatch.setattr(settings, "AI_ENCRYPTION_KEY", Fernet.generate_key().decode())

    class Stub:
        async def models(self, client, key):
            return ["vendor/model:free"]

        async def generate(self, client, key, model, prompt):
            if key == "gemini-secret":
                raise httpx.HTTPStatusError(
                    "limited",
                    request=httpx.Request("POST", "https://example.com"),
                    response=httpx.Response(429, headers={"Retry-After": "300"}),
                )
            return '{"heading":"Uttarakhand बुरांश","body":"बुरांश के फूल"}', 12

    for name in ("openrouter", "gemini"):
        monkeypatch.setitem(p.PROVIDERS, name, Stub())

    async def post(path, data, status=200):
        r = await client.post(api_prefix + path, headers=editor_headers, json=data)
        assert r.status_code == status, r.text
        return r.json().get("data")

    for provider in ("openrouter", "gemini"):
        await post(
            "/ai/provider",
            {
                "provider": provider,
                "model": "vendor/model:free",
                "key": provider + "-secret",
                "fallback": True,
                "unbilled": True,
                "minute_limit": 10,
            },
        )
    topic = await post("/topics", {"title": "Uttarakhand Flowers"}, 201)
    await post("/topics", {"title": "uttarakhand flowers!"}, 409)
    source = await post(
        "/research-sources",
        {
            "topic_id": topic["id"],
            "title": "Flower report",
            "url": "https://uttarakhand.gov.in/",
        },
        201,
    )
    request = {
        "kind": "script",
        "category": "flowers",
        "source_id": source["id"],
        "language": "Garhwali",
        "provider": "gemini",
    }
    await post("/ai/generate", request, 422)
    await post(
        "/ai/sources/" + str(source["id"]),
        {
            "subject": "flowers",
            "notes": "Uttarakhand flowers in the hills.",
            "classification": "folklore",
            "verified": True,
        },
    )
    draft = await post("/ai/generate", request)
    response = await client.get(api_prefix + "/ai/settings", headers=editor_headers)
    assert "secret" not in response.text and "encrypted" not in response.text
    usage = response.json()["data"]["usage"]
    assert usage["gemini"]["retry_at"] and usage["openrouter"]["tokens"] == 12
    data = {"language_checked": False, "facts_checked": True, "body": "बुरांश के फूल"}
    path = f"/ai/drafts/{draft}/approve"
    await post(path, data, 422)
    data["language_checked"] = True
    await post(path, data)
    await post(path, data, 409)
    await post("/ai/routine", {"daily": True, "primary": "gemini"},422)

    await post("/ai/generate", request, 409)
    await client.patch(
        api_prefix + "/research-sources/" + str(source["id"]),
        headers=editor_headers,
        json={"content": "changed"},
    )
    await post("/ai/generate", request, 422)
