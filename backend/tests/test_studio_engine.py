"""Unit & render tests for free-first AI providers, Wikimedia stock, TTS, and 1080p templates."""

import pytest
from PIL import Image

from app.core.config import settings
from app.core.exceptions import ValidationAppError
from app.services import providers, render, speech, stock
from app.services.studio_pipeline import VideoPackageOutput


def test_paid_api_prevention(monkeypatch):
    monkeypatch.setattr(settings, "ALLOW_PAID_APIS", False)
    or_provider = providers.OpenRouter()
    assert or_provider.free({"id": "meta-llama/llama:free", "pricing": {"prompt": "0", "completion": "0"}})
    assert not or_provider.free({"id": "openai/gpt-4o", "pricing": {"prompt": "0.005", "completion": "0.015"}})

    with pytest.raises(ValidationAppError):
        import asyncio
        asyncio.run(or_provider.generate(None, "k", "openai/gpt-4o", "hi"))


def test_wikimedia_trusted_and_license_filtering():
    assert stock.trusted("https://upload.wikimedia.org/wikipedia/commons/a/a1/Himalaya.jpg", "wikimedia")
    assert stock.trusted("https://commons.wikimedia.org/wiki/File:Himalaya.jpg", "wikimedia")
    assert not stock.trusted("https://evil.example.com/Himalaya.jpg", "wikimedia")


def test_tts_voice_config(monkeypatch):
    monkeypatch.setattr(settings, "TTS_PROVIDER", "azure")
    monkeypatch.setattr(settings, "AZURE_SPEECH_KEY", "test-key")
    monkeypatch.setattr(settings, "AZURE_SPEECH_REGION", "centralindia")
    monkeypatch.setattr(settings, "TTS_HI_VOICE", "hi-IN-SwaraNeural")
    v = speech.voice("hi-IN")
    assert v is not None
    assert v["provider"] == "azure"
    assert v["name"] == "hi-IN-SwaraNeural"

    monkeypatch.setattr(settings, "TTS_PROVIDER", "sarvam")
    monkeypatch.setattr(settings, "SARVAM_API_KEY", "sarvam-key")
    monkeypatch.setattr(settings, "TTS_EN_VOICE", "meera")
    v_en = speech.voice("en-IN")
    assert v_en is not None and v_en["provider"] == "sarvam"


def test_video_package_schema_and_1080p_templates():
    assert render.TEMPLATES["short"] == (1080, 1920)
    assert render.TEMPLATES["reel"] == (1080, 1920)
    assert render.TEMPLATES["documentary"] == (1920, 1080)

    pkg = VideoPackageOutput.model_validate(
        {
            "title": "Nanda Devi Sanctuary",
            "description": "A short visual essay on Nanda Devi Biosphere Reserve.",
            "instagram_caption": "Exploring Nanda Devi Sanctuary in Garhwal.",
            "facebook_caption": "Discover the alpine biosphere of Nanda Devi.",
            "hashtags": ["#Uttarakhand", "#NandaDevi"],
            "thumbnail_concept": "Snow peak at dawn with ivory serif title.",
            "hindi_narration": "गढ़वाल हिमालय की ऊंचाइयों में नंदा देवी अभयारण्य स्थित है।",
            "google_vids_prompt": "Create a 9:16 30s Himalayan documentary reel with forest green and ivory titles.",
            "scenes": [
                {
                    "narration": "High in Garhwal rises Nanda Devi.",
                    "caption": "Nanda Devi, Garhwal",
                    "visual_query": "Garhwal Himalaya snow peak",
                    "storyboard_note": "Slow aerial push-in over snow ridge",
                    "seconds": 5,
                },
                {
                    "narration": "Alpine meadows bloom after monsoon rains.",
                    "caption": "Alpine meadows",
                    "visual_query": "Himalayan alpine meadow",
                    "storyboard_note": "Low-angle tracking shot through wildflowers",
                    "seconds": 5,
                },
            ],
        }
    )
    assert len(pkg.scenes) == 2
    assert "9:16" in pkg.google_vids_prompt


@pytest.mark.asyncio
async def test_render_1080p_short_actual_output(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    img_path = tmp_path / ("a" * 32 + ".png")
    Image.new("RGB", (1080, 1920), "#1f513b").save(img_path, format="PNG")

    plan = render.Plan(
        title="Uttarakhand Short",
        template="short",
        scenes=[render.Scene(visual=1, caption="Kedarnath Valley", seconds=2)],
        intro="Pahadnama",
        transition="fade",
    )

    progress_updates = []

    async def on_progress(pct: int):
        progress_updates.append(pct)

    out_name, duration = await render.render(
        plan,
        {1: (img_path, "image", None)},
        None,
        on_progress,
    )
    out_file = tmp_path / out_name
    assert out_file.is_file()
    assert out_file.read_bytes()[4:8] == b"ftyp"
    assert duration >= 2.0
    assert 99 in progress_updates
