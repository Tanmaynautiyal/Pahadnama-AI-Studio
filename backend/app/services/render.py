"""Frame-aligned scene assembly. No user file names or text enter filter expressions."""

import asyncio
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Literal
from uuid import uuid4

import imageio_ffmpeg
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.exceptions import ValidationAppError
from app.services import speech

FPS = 25
LIMIT = 250 * 1024 * 1024
TEMPLATES = {
    "short": (1080, 1920),
    "reel": (1080, 1920),
    "documentary": (1920, 1080),
}
MIME = {
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
}


class Scene(BaseModel):
    visual: int = Field(gt=0)
    caption: str = Field(default="", max_length=180)
    narration: int | None = None
    seconds: float = Field(default=4, ge=1, le=60)


class Plan(BaseModel):
    offline: bool = False
    target_seconds: int | None = Field(None, ge=10, le=600)
    title: str = Field(min_length=1, max_length=120)
    template: Literal["short", "reel", "documentary"]
    scenes: list[Scene] = Field(min_length=1, max_length=60)
    intro: str = Field(default="", max_length=110)
    outro: str = Field(default="", max_length=110)
    transition: Literal["fade", "cut"] = "fade"
    logo: int | None = None
    music: int | None = None
    music_volume: float = Field(default=0.12, ge=0, le=0.4)
    language: Literal["hi-IN", "en-IN"] | None = None
    script_id: int | None = None


def root():
    d = settings.MEDIA_ROOT.resolve()
    d.mkdir(parents=True, exist_ok=True)
    return d


def asset_path(name):
    if not re.fullmatch(r"[a-f0-9]{32}\.(mp4|mov|jpg|png|wav|mp3)", name):
        raise ValidationAppError("Select an imported file from the library.")
    p = root() / name
    if p.is_symlink() or not p.is_file():
        raise ValidationAppError("Media file is missing.")
    return p


def binary():
    return settings.FFMPEG_PATH or imageio_ffmpeg.get_ffmpeg_exe()


def command(args):
    return [
        binary(),
        "-hide_banner",
        "-nostdin",
        "-y",
        "-filter_threads",
        "2",
        "-filter_complex_threads",
        "2",
        *map(str, args),
    ]


def inspect_media(path):
    with path.open("rb") as f:
        head = f.read(32)
    if head.startswith(b"\xff\xd8\xff"):
        suffix = ".jpg"
    elif head.startswith(b"\x89PNG\r\n\x1a\n"):
        suffix = ".png"
    elif head[4:8] == b"ftyp":
        suffix = ".mov" if head[8:12] == b"qt  " else ".mp4"
    elif head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        suffix = ".wav"
    elif head.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
        suffix = ".mp3"
    else:
        raise ValidationAppError("Use MP4, MOV, JPG, PNG, MP3 or WAV media.")
    kind = MIME[suffix].split("/")[0]
    if kind == "image":
        from PIL import Image

        with Image.open(path) as im:
            if (
                max(im.size) > 8 * min(im.size)
                or im.width * im.height > 24000000
                or getattr(im, "n_frames", 1) != 1
            ):
                raise ValidationAppError("Use one image up to 24 megapixels.")
            im.verify()
    args = [
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "mov,wav,mp3,png_pipe,jpeg_pipe,image2",
        "-threads",
        "2",
        "-i",
        path,
        "-map",
        "0:a:0" if kind == "audio" else "0:v:0",
        "-t",
        "0.15",
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(command(args), capture_output=True, timeout=20, check=False)
    info = result.stderr.decode(errors="replace")
    if result.returncode:
        raise ValidationAppError("Media cannot be decoded.")
    if kind == "image":
        return suffix, kind, None
    if kind == "video":
        dims = re.search(r"Video: [^\n]*? (\d{2,5})x(\d{2,5})", info)
        if (
            not dims
            or max(int(dims[1]), int(dims[2])) > 8 * min(int(dims[1]), int(dims[2]))
            or int(dims[1]) * int(dims[2]) > 10000000
        ):
            raise ValidationAppError("Unsupported video dimensions.")
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    if not duration:
        raise ValidationAppError("Missing duration.")
    seconds = int(duration[1]) * 3600 + int(duration[2]) * 60 + float(duration[3])
    if not 0.08 <= seconds <= 3600:
        raise ValidationAppError("Invalid media duration.")
    return suffix, kind, seconds


async def run(args, cwd, timeout=240):
    # Windows uses SelectorEventLoop for psycopg. Poll this child without blocking the loop.
    proc = subprocess.Popen(  # noqa: ASYNC220
        command(["-v", "error", *args]),
        cwd=cwd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(timeout):
            while proc.poll() is None:
                await asyncio.sleep(0.15)
        if proc.returncode:
            raise ValidationAppError(
                "FFmpeg could not process this scene. Check codecs and available storage."
            )
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def stamp(frames, ass=False):
    ms = frames * 1000 // FPS
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return (
        f"{h}:{m:02}:{s:02}.{ms // 10:02}" if ass else f"{h:02}:{m:02}:{s:02},{ms:03}"
    )


def clean(value):
    return " ".join(re.sub(r"[{}\\<>]", "", value).split())


def captions(width, height, events):
    font = re.sub("[^A-Za-z0-9 -]", "", settings.SUBTITLE_FONT) or "Arial"
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
    ]
    for name, size, align, margin in [
        ("Text", 62, 2, int(height * 0.14)),
        ("Title", 86, 5, 40),
        ("Label", 37, 7, 60),
        ("Review", 42, 5, 50),
    ]:
        lines.append(
            f"Style: {name},{font},{size},&H00F2FAFF,&H00FFFFFF,&H00202016,&H60000000,1,0,0,0,100,100,0,0,1,3,1,{align},65,65,{margin},1"
        )
    lines += [
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    srt = []
    for start, end, style, value in events:
        text = clean(value)
        if not text:
            continue
        effect = r"{\fad(100,100)}" if style != "Label" else ""
        lines.append(
            f"Dialogue: 0,{stamp(start, True)},{stamp(end, True)},{style},,0,0,0,,{effect}{text}"
        )
        if style == "Text":
            srt.append(f"{len(srt) + 1}\n{stamp(start)} --> {stamp(end)}\n{text}\n")
    return "\n".join(lines) + "\n", "\n".join(srt)


def thumbnail(video, path, at):
    from moviepy import VideoFileClip

    with VideoFileClip(str(video), audio=False) as clip:
        clip.save_frame(str(path), t=at)


async def mix_music(work, volume):
    """Loop the bed by sample count, independent of container timestamps."""
    import numpy as np

    bed_path = work / "bed.pcm"
    if bed_path.stat().st_size < 4:
        raise ValidationAppError("Music track is empty.")
    with (
        (work / "track.pcm").open("rb") as narration,
        bed_path.open("rb") as bed,
        (work / "mixed.pcm").open("wb") as out,
    ):
        while raw := narration.read(96000):
            await asyncio.sleep(0)
            needed = 2 * len(raw)
            music = bytearray()
            while len(music) < needed:
                block = bed.read(needed - len(music))
                if not block:
                    bed.seek(0)
                    continue
                music.extend(block)
            voice = np.frombuffer(raw, dtype="<i2").astype(np.float32)[:, None]
            stereo = np.frombuffer(music, dtype="<i2").reshape(-1, 2)
            out.write(
                np.clip(voice + stereo * volume, -32767, 32767).astype("<i2").tobytes()
            )


async def render(plan, assets, voice, progress):
    width, height = TEMPLATES[plan.template]
    token = uuid4().hex
    with tempfile.TemporaryDirectory(dir=root(), prefix="job-") as folder:
        work = Path(folder)
        soundtrack = work / "track.pcm"
        parts = [(None, plan.intro)] if plan.intro else []
        parts.extend((s, "") for s in plan.scenes)
        if plan.outro:
            parts.append((None, plan.outro))
        events = []
        total = 0
        for i, (scene, card) in enumerate(parts):
            await progress(2 + int(76 * i / len(parts)))
            path = None
            voice_file = None
            seconds = 2
            if scene:
                path, _, stock = assets[scene.visual]
                seconds = scene.seconds
                if scene.narration:
                    voice_file, seconds, _ = assets[scene.narration]
                elif voice and scene.caption.strip():
                    voice_file = work / f"voice{i}.wav"
                    data = await speech.PROVIDERS[voice["provider"]].speak(
                        plan.language, voice["name"], scene.caption
                    )
                    voice_file.write_bytes(data)
                    _, _, seconds = await asyncio.to_thread(inspect_media, voice_file)
                if seconds > 120:
                    raise ValidationAppError(
                        "Split narration into clips of at most two minutes."
                    )
            frames = math.ceil(seconds * FPS)
            if plan.target_seconds:
                remaining = plan.target_seconds * FPS - total
                if scene and plan.offline:
                    weights = sum(s.seconds for s in plan.scenes[i:])
                    frames = max(frames, int(remaining * scene.seconds / weights))
                if i == len(parts) - 1:
                    if frames > remaining:
                        raise ValidationAppError(
                            "Narration exceeds requested duration."
                        )
                    frames = remaining
            duration = frames / FPS
            if total + frames > FPS * 1800:
                raise ValidationAppError("Render exceeds 30 minutes.")
            if scene:
                if stock:
                    events.append(
                        (
                            total,
                            total + frames,
                            "Label",
                            "Illustrative stock · " + stock,
                        )
                    )
                if scene.caption:
                    events.append((total, total + frames, "Text", scene.caption))
            else:
                events.append((total, total + frames, "Title", card))
            total += frames
            if not path:
                args = [
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c=0x113e30:s={width}x{height}:r={FPS}",
                ]
            else:
                args = (
                    ["-loop", "1", "-framerate", FPS]
                    if path.suffix in (".jpg", ".png")
                    else ["-stream_loop", "-1"]
                )
                args += ["-protocol_whitelist", "file", "-threads", 2, "-i", path]
            samples = frames * 48000 // FPS
            pcm = b""
            if voice_file:
                await run(
                    [
                        "-protocol_whitelist",
                        "file",
                        "-i",
                        voice_file,
                        "-vn",
                        "-ar",
                        48000,
                        "-ac",
                        1,
                        "-t",
                        duration,
                        "-f",
                        "s16le",
                        "segment.pcm",
                    ],
                    work,
                )
                pcm = (work / "segment.pcm").read_bytes()
                if not pcm:
                    raise ValidationAppError("No decodable narration.")
            with soundtrack.open("ab") as out:
                out.write(pcm[: samples * 2].ljust(samples * 2, b"\x00"))
            vf = f"fps={FPS},scale={width}:{height}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={width}:{height},setsar=1,format=yuv420p"
            if plan.transition == "fade" and duration > 0.5:
                vf += f",fade=in:d=0.18,fade=out:st={duration - 0.18:.3f}:d=0.18"
            await run(
                [
                    *args,
                    "-map",
                    "0:v:0",
                    "-an",
                    "-vf",
                    vf,
                    "-t",
                    duration,
                    "-c:v",
                    "libx264",
                    "-threads",
                    3,
                    "-preset",
                    "ultrafast",
                    "-crf",
                    16,
                    f"{i}.mkv",
                ],
                work,
            )
        if voice and not voice["commercial"]:
            events.append((0, total, "Review", "PREVIEW ONLY - VOICE RIGHTS PENDING"))
        ass, srt = captions(width, height, events)
        (work / "captions.ass").write_text(ass, encoding="utf8")
        (work / "subs.srt").write_text(srt, encoding="utf8")
        (work / "list.txt").write_text(
            "".join(f"file '{i}.mkv'\n" for i in range(len(parts))), encoding="ascii"
        )
        args = [
            "-f",
            "concat",
            "-safe",
            1,
            "-i",
            "list.txt",
            "-f",
            "s16le",
            "-ar",
            48000,
            "-ac",
            1,
            "-i",
            "track.pcm",
        ]
        filters = ["[0:v]ass=captions.ass[cap]"]
        video, audio = "[cap]", "1:a:0"
        if plan.logo:
            args += ["-i", assets[plan.logo][0]]
            filters += [
                "[2:v]scale=140:140:force_original_aspect_ratio=decrease[brand]",
                "[cap][brand]overlay=W-w-52:52[withlogo]",
            ]
            video = "[withlogo]"
        if plan.music:
            await run(
                [
                    "-protocol_whitelist",
                    "file",
                    "-i",
                    assets[plan.music][0],
                    "-vn",
                    "-ar",
                    48000,
                    "-ac",
                    2,
                    "-t",
                    total / FPS,
                    "-f",
                    "s16le",
                    "bed.pcm",
                ],
                work,
            )
            await mix_music(work, plan.music_volume)
            args[args.index("track.pcm")] = "mixed.pcm"
            args[args.index("-ac") + 1] = 2
        await progress(81)
        await run(
            [
                *args,
                "-filter_complex",
                ";".join(filters),
                "-map",
                video,
                "-map",
                audio,
                "-t",
                total / FPS,
                "-c:v",
                "libx264",
                "-threads",
                4,
                "-preset",
                "veryfast",
                "-crf",
                18,
                "-pix_fmt",
                "yuv420p",
                "-ac",
                2,
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                "out.mp4",
            ],
            work,
            3600,
        )
        await progress(96)
        thumb = asyncio.create_task(
            asyncio.to_thread(
                thumbnail,
                work / "out.mp4",
                work / "cover.jpg",
                min(0.7, total / FPS / 2),
            )
        )
        try:
            await asyncio.shield(thumb)
        except asyncio.CancelledError:
            await thumb
            raise
        await progress(99)
        for src, ext in [
            ("out.mp4", ".mp4"),
            ("cover.jpg", ".jpg"),
            ("subs.srt", ".srt"),
        ]:
            os.replace(work / src, root() / (token + ext))
        return token + ".mp4", total / FPS
