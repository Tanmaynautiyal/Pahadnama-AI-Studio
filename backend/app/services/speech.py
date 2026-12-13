"""Explicitly configured Google Cloud voices. No automatic paid fallback."""

import asyncio
import base64
import io
import wave
from functools import lru_cache
from typing import Protocol
from xml.sax.saxutils import escape as xml_escape

import google.auth
import httpx
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request

from app.core.config import settings
from app.core.exceptions import ValidationAppError
from app.services.local_voice import Offline

TERMS = "https://docs.cloud.google.com/text-to-speech/quotas"


class SpeechProvider(Protocol):
    async def speak(self, language: str, voice: str, text: str) -> bytes: ...


@lru_cache(maxsize=1)
def credentials():
    return google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )[0]


def headers():
    auth = credentials()
    result = {}
    auth.before_request(
        Request(),
        "POST",
        "https://texttospeech.googleapis.com/v1/text:synthesize",
        result,
    )
    return result


class Google:
    async def speak(self, language, voice, text):
        async with httpx.AsyncClient(timeout=30) as client:
            try:
                response = await client.post(
                    "https://texttospeech.googleapis.com/v1/text:synthesize",
                    headers=await asyncio.wait_for(
                        asyncio.to_thread(headers), timeout=30
                    ),
                    json={
                        "input": {"text": text},
                        "voice": {"languageCode": language, "name": voice},
                        "audioConfig": {
                            "audioEncoding": "LINEAR16",
                            "sampleRateHertz": 48000,
                        },
                    },
                )
                audio = base64.b64decode(
                    response.raise_for_status().json()["audioContent"], validate=True
                )
                if not audio.startswith(b"RIFF"):
                    raise ValueError()
                return audio
            except (
                GoogleAuthError,
                TimeoutError,
                httpx.HTTPError,
                ValueError,
                KeyError,
            ):
                raise ValidationAppError(
                    "Speech synthesis failed. Check the voice, Google credentials and quota."
                ) from None


class AzureSpeech:
    async def speak(self, language, voice, text):
        if not settings.AZURE_SPEECH_KEY or not settings.AZURE_SPEECH_REGION:
            raise ValidationAppError("Configure AZURE_SPEECH_KEY and AZURE_SPEECH_REGION.")
        ssml = (
            f"<speak version='1.0' xml:lang='{language}'>"
            f"<voice xml:lang='{language}' name='{xml_escape(voice)}'>{xml_escape(text)}</voice>"
            "</speak>"
        )
        url = f"https://{settings.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
        async with httpx.AsyncClient(timeout=30) as client:
            try:
                resp = await client.post(
                    url,
                    headers={
                        "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY,
                        "Content-Type": "application/ssml+xml",
                        "X-Microsoft-OutputFormat": "riff-48khz-16bit-mono-pcm",
                        "User-Agent": "PahadnamaStudio",
                    },
                    content=ssml.encode("utf-8"),
                )
                audio = resp.raise_for_status().content
                if not audio.startswith(b"RIFF"):
                    raise ValueError()
                return audio
            except (TimeoutError, httpx.HTTPError, ValueError):
                raise ValidationAppError(
                    "Azure Speech synthesis failed. Check region, key, voice and free quota."
                ) from None


class SarvamTTS:
    async def speak(self, language, voice, text):
        if not settings.SARVAM_API_KEY:
            raise ValidationAppError("Configure SARVAM_API_KEY.")
        async with httpx.AsyncClient(timeout=30) as client:
            try:
                resp = await client.post(
                    "https://api.sarvam.ai/text-to-speech",
                    headers={
                        "api-subscription-key": settings.SARVAM_API_KEY,
                        "Content-Type": "application/json",
                    },
                    json={
                        "inputs": [text],
                        "target_language_code": language,
                        "speaker": voice,
                        "model": "bulbul:v2",
                        "enable_preprocessing": True,
                    },
                )
                audios = resp.raise_for_status().json().get("audios") or []
                audio = base64.b64decode(audios[0], validate=True)
                if not audio.startswith(b"RIFF"):
                    raise ValueError()
                return audio
            except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError):
                raise ValidationAppError(
                    "Sarvam TTS synthesis failed. Check key, speaker and quota."
                ) from None


class GeminiTTS:
    async def speak(self, language, voice, text):
        if not settings.GEMINI_API_KEY:
            raise ValidationAppError("Configure GEMINI_API_KEY for Gemini TTS.")
        model = "gemini-2.5-flash-preview-tts"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        async with httpx.AsyncClient(timeout=45) as client:
            try:
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                    json={
                        "contents": [{"parts": [{"text": text}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {
                                    "prebuiltVoiceConfig": {"voiceName": voice or "Kore"}
                                }
                            },
                        },
                    },
                )
                data = resp.raise_for_status().json()
                inline = data["candidates"][0]["content"]["parts"][0]["inlineData"]
                raw = base64.b64decode(inline["data"], validate=True)
                if raw.startswith(b"RIFF"):
                    return raw
                # Wrap 24kHz 16-bit mono PCM into RIFF/WAV
                buf = io.BytesIO()
                with wave.open(buf, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(raw)
                return buf.getvalue()
            except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError):
                raise ValidationAppError(
                    "Gemini TTS synthesis failed. Check key, voice and free quota."
                ) from None


PROVIDERS: dict[str, SpeechProvider] = {
    "google": Google(),
    "azure": AzureSpeech(),
    "sarvam": SarvamTTS(),
    "gemini": GeminiTTS(),
    "offline": Offline(),
}


def offline_voice(language):
    return {
        "provider": "offline",
        "name": "eSpeak NG " + language,
        "language": language,
        "commercial": bool(settings.OFFLINE_VOICE_RIGHTS.strip()),
        "terms": "https://github.com/espeak-ng/espeak-ng/blob/master/COPYING",
    }


def voice(language):
    provider = settings.TTS_PROVIDER
    name = settings.TTS_HI_VOICE if language == "hi-IN" else settings.TTS_EN_VOICE
    if provider not in PROVIDERS:
        return None
    if provider == "offline":
        return offline_voice(language)
    if provider == "google" and (not settings.GOOGLE_TTS_ADC or not name.startswith(language + "-")):
        return None
    if provider == "azure" and (not settings.AZURE_SPEECH_KEY or not settings.AZURE_SPEECH_REGION or not name):
        return None
    if provider == "sarvam" and (not settings.SARVAM_API_KEY or not name):
        return None
    if provider == "gemini" and not settings.GEMINI_API_KEY:
        return None
    return {
        "provider": provider,
        "language": language,
        "name": name or "Kore",
        "terms": TERMS,
        "commercial": bool(
            settings.TTS_RIGHTS_REFERENCE.strip()
            and (
                not name
                or name in [v.strip() for v in settings.TTS_COMMERCIAL_VOICES.split(",")]
            )
        ),
    }
