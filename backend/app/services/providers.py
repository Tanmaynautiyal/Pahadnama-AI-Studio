"""Free-model discovery, request accounting and bounded failover."""

import asyncio
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.exceptions import RateLimitError, ValidationAppError
from app.core.security import decrypt_secret
from app.models.ai import Attempt


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    heading: str = Field(min_length=1, max_length=300)
    body: str = Field(min_length=1, max_length=12000)


def secret(config, name: str | None = None):
    if config.get("encrypted"):
        return decrypt_secret(
            config["encrypted"], error_message="Re-enter the provider key."
        )
    if name:
        env_key = {
            "gemini": settings.GEMINI_API_KEY,
            "openrouter": settings.OPENROUTER_API_KEY,
            "groq": settings.GROQ_API_KEY,
        }.get(name, "").strip()
        if env_key:
            return env_key
    raise ValidationAppError("Configure an API key in .env or Settings.")


class Provider(Protocol):
    async def models(self, client: httpx.AsyncClient, key: str) -> list[str]: ...
    async def generate(
        self, client: httpx.AsyncClient, key: str, model: str, prompt: str
    ) -> tuple[str, int]: ...


class Gemini:
    root = "https://generativelanguage.googleapis.com/v1beta/models"

    async def models(self, client, key):
        response = await client.get(
            self.root, headers={"x-goog-api-key": key}, params={"pageSize": 1000}
        )
        return [
            m["name"].removeprefix("models/")
            for m in response.raise_for_status().json()["models"]
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]

    async def generate(self, client, key, model, prompt):
        response = await client.post(
            self.root + "/" + model + ":generateContent",
            headers={"x-goog-api-key": key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "maxOutputTokens": 4096,
                    "responseSchema": {
                        "type": "OBJECT",
                        "properties": {
                            "body": {"type": "STRING"},
                            "heading": {"type": "STRING"},
                        },
                        "required": ["heading", "body"],
                    },
                },
            },
        )
        data = response.raise_for_status().json()
        return data["candidates"][0]["content"]["parts"][-1]["text"], int(
            data.get("usageMetadata", {}).get("totalTokenCount", 0)
        )


class OpenRouter:
    root = "https://openrouter.ai/api/v1"

    @staticmethod
    def free(m):
        prices = m.get("pricing") or {}
        return (
            m["id"].endswith(":free")
            and all(float(prices.get(k, 1)) == 0 for k in ("prompt", "completion"))
            and all(float(v) == 0 for v in prices.values() if v is not None)
        )

    async def models(self, client, key):
        headers = {"Authorization": "Bearer " + key}
        (await client.get(self.root + "/key", headers=headers)).raise_for_status()
        response = await client.get(self.root + "/models", headers=headers)
        return [
            m["id"] for m in response.raise_for_status().json()["data"] if self.free(m)
        ]

    async def generate(self, client, key, model, prompt):
        if not settings.ALLOW_PAID_APIS and not model.endswith(":free"):
            raise ValidationAppError("Only free model variants are allowed unless ALLOW_PAID_APIS=true.")
        provider_rules = (
            {}
            if settings.ALLOW_PAID_APIS
            else {
                "provider": {
                    "max_price": {"prompt": 0, "completion": 0, "request": 0},
                    "allow_fallbacks": False,
                }
            }
        )
        response = await client.post(
            self.root + "/chat/completions",
            headers={"Authorization": "Bearer " + key},
            json={
                "model": model,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
                **provider_rules,
                "response_format": {"type": "json_object"},
            },
        )
        data = response.raise_for_status().json()
        return data["choices"][0]["message"]["content"], int(
            data.get("usage", {}).get("total_tokens", 0)
        )


class Groq:
    root = "https://api.groq.com/openai/v1"

    async def models(self, client, key):
        response = await client.get(
            self.root + "/models",
            headers={"Authorization": "Bearer " + key},
        )
        return [
            m["id"]
            for m in response.raise_for_status().json().get("data", [])
            if m.get("active", True) and "whisper" not in m["id"].lower()
        ]

    async def generate(self, client, key, model, prompt):
        response = await client.post(
            self.root + "/chat/completions",
            headers={"Authorization": "Bearer " + key},
            json={
                "model": model,
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
            },
        )
        data = response.raise_for_status().json()
        return data["choices"][0]["message"]["content"], int(
            data.get("usage", {}).get("total_tokens", 0)
        )


PROVIDERS: dict[str, Provider] = {
    "gemini": Gemini(),
    "openrouter": OpenRouter(),
    "groq": Groq(),
}


async def reserve(uid, name, model, config):
    async with AsyncSessionLocal() as db:
        await db.execute(text("SELECT pg_advisory_xact_lock(:uid)"), {"uid": uid})
        now = datetime.now(UTC)
        recent = list(
            await db.scalars(
                select(Attempt).where(
                    Attempt.user_id == uid,
                    Attempt.provider == name,
                    (Attempt.created_at > now - timedelta(days=1))
                    | (Attempt.retry_at > now),
                )
            )
        )
        if (
            any(a.retry_at and a.retry_at > now for a in recent)
            or len(recent) >= config["daily_limit"]
            or sum(a.created_at > now - timedelta(minutes=1) for a in recent)
            >= config["minute_limit"]
        ):
            raise RateLimitError(
                "Provider budget exhausted or cooling down. Try later."
            )
        entry = Attempt(user_id=uid, provider=name, model=model)
        db.add(entry)
        await db.commit()
        return entry.id


def delay(value):
    try:
        return max(60, int(value))
    except (TypeError, ValueError):
        try:
            return max(
                60,
                int((parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds())
                + 1,
            )
        except (TypeError, ValueError, OverflowError):
            return 60


async def call(uid, name, config, prompt=None, *, raw_json=False):
    model = config.get("model", "")
    if name == "gemini" and not config.get("unbilled") and not settings.ALLOW_PAID_APIS:
        raise ValidationAppError("Confirm an unbilled Gemini project first.")
    provider = PROVIDERS[name]
    key = secret(config, name)
    for attempt in range(2):
        entry_id = await reserve(uid, name, model, config)
        outcome, tokens, retry_at = "failed", 0, None
        try:
            async with (
                asyncio.timeout(45),
                httpx.AsyncClient(timeout=30, follow_redirects=False) as client,
            ):
                models = await provider.models(client, key)
                if prompt is None:
                    outcome = "connected"
                    return models
                if not model or model not in models:
                    raise ValidationAppError(
                        "Selected model is unavailable. Refresh models in Settings."
                    )
                raw, tokens = await provider.generate(client, key, model, prompt)
                if raw_json:
                    import json

                    parsed = json.loads(raw)
                    outcome = "success"
                    return parsed
                output = Output.model_validate_json(raw)
                outcome = "success"
                return output
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                retry_at = datetime.now(UTC) + timedelta(
                    seconds=delay(exc.response.headers.get("Retry-After"))
                )
                outcome = "limited"
                raise RateLimitError(
                    "Provider rate limit reached. Cooldown recorded."
                ) from None
            if status < 500:
                raise ValidationAppError(
                    "Provider rejected the request. Check credentials and model support."
                ) from None
        except (TimeoutError, httpx.RequestError):
            pass
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise ValidationAppError(
                "Provider returned invalid structured data."
            ) from None
        finally:
            async with AsyncSessionLocal() as db:
                entry = await db.get(Attempt, entry_id)
                entry.outcome, entry.tokens, entry.retry_at = outcome, tokens, retry_at
                await db.commit()
        if not attempt:
            await asyncio.sleep(1)
    raise ValidationAppError("Provider temporarily unavailable.")


def _env_config(name: str) -> dict | None:
    if not settings.has_env_ai_key(name):
        return None
    default_model = {
        "gemini": settings.GEMINI_MODEL,
        "openrouter": settings.OPENROUTER_MODEL,
        "groq": settings.GROQ_MODEL,
    }.get(name, "")
    return {
        "model": default_model,
        "unbilled": True,
        "fallback": True,
        "minute_limit": settings.AI_FREE_MINUTE_LIMIT,
        "daily_limit": settings.AI_FREE_DAILY_LIMIT,
    }


async def generate(pref, prompt, primary=None, *, raw_json=False):
    name = primary or pref.primary
    config = pref.providers.get(name) or _env_config(name)
    if not config:
        raise ValidationAppError("Configure the selected provider in Settings or .env.")
    try:
        return await call(pref.user_id, name, config, prompt, raw_json=raw_json), name
    except (ValidationAppError, RateLimitError):
        for backup_name in ("openrouter", "groq"):
            if backup_name == name:
                continue
            backup = pref.providers.get(backup_name) or _env_config(backup_name)
            if not backup or not backup.get("fallback") or not backup.get("model"):
                continue
            try:
                return (
                    await call(
                        pref.user_id, backup_name, backup, prompt, raw_json=raw_json
                    ),
                    backup_name,
                )
            except (ValidationAppError, RateLimitError):
                continue
        raise
