import asyncio
import subprocess
from array import array

import pytest

from app.core.config import settings
from app.services import render as r


@pytest.mark.asyncio
@pytest.mark.parametrize("template", ["reel", "documentary"])
async def test_output(tmp_path, monkeypatch, template):
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)

    def execute(*args):
        return subprocess.run(
            r.command(args), cwd=tmp_path, capture_output=True, check=True
        ).stdout

    from PIL import Image

    Image.new("RGB", (600, 480), "red").save(tmp_path / "a.jpg")
    Image.new("RGBA", (100, 90), "yellow").save(tmp_path / "logo.png")
    execute(
        "-f",
        "lavfi",
        "-i",
        "color=blue:s=480x600:r=25",
        "-t",
        "1",
        "-c:v",
        "libx264",
        "b.mp4",
    )
    execute(
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "1", "a.wav"
    )
    execute(
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=200:sample_rate=48000",
        "-t",
        "2",
        "music.wav",
    )
    files = {
        i: (
            tmp_path / name,
            r.inspect_media(tmp_path / name)[2],
            "Pexels" if i == 2 else None,
        )
        for i, name in enumerate(["a.jpg", "a.wav", "b.mp4", "logo.png", "music.wav"])
    }
    files[5] = files.pop(0)
    plan = r.Plan(
        title="Test",
        template=template,
        scenes=[
            r.Scene(visual=5, caption="Uttarakhand", narration=1),
            r.Scene(visual=2, caption="उत्तराखंड", seconds=1),
        ],
        logo=3,
        music=4,
        music_volume=0.03,
        intro="Studio",
        outro="End",
    )

    async def update(n):
        pass

    name, duration = await r.render(plan, files, None, update)
    path = tmp_path / name
    assert path.with_suffix(".jpg").is_file() and duration == 6
    assert "00:00:02,000 --> 00:00:03,000" in path.with_suffix(".srt").read_text(
        encoding="utf8"
    )
    execute("-xerror", "-i", path, "-f", "null", "-")
    from moviepy import VideoFileClip

    with VideoFileClip(str(path), audio=False) as clip:
        assert (
            tuple(clip.size) == r.TEMPLATES[template]
            and abs(clip.duration - duration) < 0.05
        )
        assert (
            clip.get_frame(2.5)[300, 300, 0] > 180
            and clip.get_frame(3.5)[300, 300, 2] > 160
        )
    samples = array(
        "h", execute("-i", path, "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", "-")
    )
    assert abs(len(samples) / 48000 - duration) < 0.05
    audible = [i / 48000 for i, s in enumerate(samples) if abs(s) > 1000]
    assert abs(audible[0] - 2) < 0.03 and abs(audible[-1] - 3) < 0.03
    assert not list(tmp_path.glob("job-*"))


@pytest.mark.asyncio
async def test_cancel_and_bad_media(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "MEDIA_ROOT", tmp_path)
    plan = r.Plan(
        title="Cancel", template="reel", scenes=[r.Scene(visual=1, caption="Test")]
    )

    async def update(value):
        pass

    async def blocked(*args, **kwargs):
        await asyncio.sleep(60)

    from PIL import Image

    path = tmp_path / "scene.jpg"
    Image.new("RGB", (720, 580), "green").save(path)
    monkeypatch.setattr(r, "run", blocked)
    task = asyncio.create_task(r.render(plan, {1: (path, None, None)}, None, update))
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not list(tmp_path.glob("job-*"))
    assert path.exists()
    with pytest.raises(r.ValidationAppError):
        r.asset_path("../scene.jpg")
