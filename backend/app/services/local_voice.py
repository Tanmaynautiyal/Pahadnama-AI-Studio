"""Offline synthesis with the packaged eSpeak NG retrieval API."""

import asyncio
import ctypes as c
import io
import threading
import wave
from functools import lru_cache
from pathlib import Path

import espeakng_loader

from app.core.exceptions import ValidationAppError

_lock = threading.Lock()
_callback = c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)


@lru_cache
def engine():
    lib = c.CDLL(espeakng_loader.get_library_path())
    rate = lib.espeak_Initialize(
        2, 0, str(Path(espeakng_loader.get_data_path()).parent).encode(), 0
    )
    if rate <= 0:
        raise ValidationAppError("Offline speech unavailable.")
    return lib, rate


def encode(language, text):
    with _lock:
        lib, rate = engine()
        audio = bytearray()

        @_callback
        def collect(samples, n, events):
            if samples and n:
                audio.extend(c.string_at(samples, n * 2))
            return 0

        lib.espeak_SetSynthCallback(collect)
        voice = {"hi-IN": b"hi", "en-IN": b"en"}[language]
        value = text.encode()
        if (
            lib.espeak_SetVoiceByName(voice)
            or lib.espeak_Synth(
                value, c.c_size_t(len(value) + 1), 0, 1, 0, 1, None, None
            )
            or not audio
        ):
            raise ValidationAppError("Offline speech synthesis failed.")
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", ""))
            wav.writeframes(audio)
        return output.getvalue()


class Offline:
    async def speak(self, language, voice, text):
        return await asyncio.to_thread(encode, language, text)
