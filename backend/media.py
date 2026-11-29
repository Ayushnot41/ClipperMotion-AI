"""Source probing, audio-to-video normalization, FFmpeg resolution & downloads."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import av
import imageio_ffmpeg

PLATFORMS = {
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "twitch.tv": "twitch",
    "kick.com": "kick",
    "vimeo.com": "vimeo",
    "rumble.com": "rumble",
    "drive.google.com": "drive",
    "zoom.us": "zoom",
    "loom.com": "loom",
    "riverside.fm": "riverside",
    "streamyard.com": "streamyard",
    "facebook.com": "facebook",
    "fb.watch": "facebook",
    "linkedin.com": "linkedin",
    "x.com": "twitter",
    "twitter.com": "twitter",
    "instagram.com": "instagram",
    "tiktok.com": "tiktok",
}

SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".mp3", ".wav", ".m4a"}
AUDIO_ONLY_EXTENSIONS = {".mp3", ".wav", ".m4a"}


def resolve_ffmpeg() -> str:
    env_bin = os.environ.get("FFMPEG")
    if env_bin and Path(env_bin).is_file():
        return str(Path(env_bin))
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    return str(imageio_ffmpeg.get_ffmpeg_exe())


def resolve_ffprobe() -> str | None:
    env_bin = os.environ.get("FFPROBE")
    if env_bin and Path(env_bin).is_file():
        return str(Path(env_bin))
    on_path = shutil.which("ffprobe")
    if on_path:
        return on_path
    sibling = Path(resolve_ffmpeg()).with_name("ffprobe.exe")
    return str(sibling) if sibling.is_file() else None


FFMPEG = resolve_ffmpeg()
FFPROBE = resolve_ffprobe()


def command(args: list[Any], timeout: int | None = None, cwd: Path | None = None) -> bytes:
    proc = subprocess.run(
        [str(a) for a in args],
        capture_output=True,
        timeout=timeout,
        cwd=str(cwd) if cwd else None,
    )
    if proc.returncode:
        err = proc.stderr.decode(errors="replace")[-1800:].strip()
        raise ValueError(err or "Media command failed.")
    return proc.stdout


def inspect(path: Path | str) -> dict[str, Any]:
    """Inspect real media dimensions, duration, codecs, and audio presence."""
    target = Path(path)
    if not target.is_file():
        raise ValueError(f"Media file not found: {target}")
    if FFPROBE:
        raw = json.loads(
            command(
                [FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", target]
            )
        )
        video = next(
            (
                v
                for v in raw.get("streams", [])
                if v.get("codec_type") == "video"
                and not v.get("disposition", {}).get("attached_pic")
            ),
            None,
        )
        if not video:
            raise ValueError("A playable video stream is required.")
        duration = float(raw.get("format", {}).get("duration") or video.get("duration") or 0)
        if not 0 < duration < float("inf"):
            raise ValueError("Cannot determine source duration.")
        audio_stream = next(
            (v for v in raw.get("streams", []) if v.get("codec_type") == "audio"), None
        )
        return {
            "durationSec": round(duration, 3),
            "width": int(video["width"]),
            "height": int(video["height"]),
            "videoCodec": str(video.get("codec_name") or "unknown"),
            "audioCodec": str(audio_stream.get("codec_name")) if audio_stream else None,
            "audio": audio_stream is not None,
        }

    # PyAV fallback when external ffprobe binary is unavailable (standard on Windows imageio-ffmpeg)
    try:
        with av.open(str(target)) as container:
            v_streams = [s for s in container.streams if s.type == "video"]
            a_streams = [s for s in container.streams if s.type == "audio"]
            if not v_streams:
                raise ValueError("A playable video stream is required.")
            v = v_streams[0]
            duration = 0.0
            if container.duration:
                duration = float(container.duration) / float(av.time_base)
            elif v.duration and v.time_base:
                duration = float(v.duration * v.time_base)
            if not 0 < duration < float("inf"):
                raise ValueError("Cannot determine source duration.")
            return {
                "durationSec": round(duration, 3),
                "width": int(v.width or 0),
                "height": int(v.height or 0),
                "videoCodec": str(v.codec_context.name),
                "audioCodec": str(a_streams[0].codec_context.name) if a_streams else None,
                "audio": len(a_streams) > 0,
            }
    except av.FFmpegError as exc:
        raise ValueError(f"Unreadable media file: {exc}") from exc


def normalize_audio_upload(audio_path: Path, output_mp4: Path) -> Path:
    """Wrap an uploaded MP3/WAV/M4A track in a clean 1280x720 dark canvas MP4."""
    import cv2
    import numpy as np

    still_png = output_mp4.with_suffix(".canvas.png")
    canvas = np.zeros((720, 1280, 3), dtype=np.uint8)
    canvas[:, :] = (24, 18, 36)
    cv2.putText(
        canvas,
        "ClipperMotion Audio Studio",
        (360, 340),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.25,
        (250, 204, 21),
        3,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        audio_path.name[:48],
        (360, 400),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        (228, 228, 231),
        2,
        cv2.LINE_AA,
    )
    cv2.imwrite(str(still_png), canvas)
    try:
        command(
            [
                FFMPEG,
                "-y",
                "-loglevel",
                "error",
                "-loop",
                "1",
                "-framerate",
                "30",
                "-i",
                still_png,
                "-i",
                audio_path,
                "-shortest",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                output_mp4,
            ],
            timeout=120,
        )
    finally:
        still_png.unlink(missing_ok=True)
    return output_mp4


def platform(url: str) -> str:
    u = urlsplit(url.strip())
    host = (u.hostname or "").lower()
    if u.scheme in ("http", "https") and not u.username and not u.password:
        for domain, name in PLATFORMS.items():
            if host == domain or host.endswith("." + domain):
                if name == "youtube" and "/live" in u.path.lower():
                    return "youtube_live"
                return name
        if any(u.path.lower().endswith(ext) for ext in (".mp4", ".mov", ".mkv", ".webm")):
            return "unknown"
    raise ValueError("Enter an HTTP/HTTPS video link from a supported platform.")


def downloader() -> list[str]:
    args = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--ignore-config",
        "--no-playlist",
        "--ffmpeg-location",
        FFMPEG,
        "--extractor-args",
        "youtube:player_client=android_vr,tv_embedded,web",
        "--socket-timeout",
        "15",
        "--retries",
        "1",
        "--no-warnings",
        "--no-progress",
    ]
    cookies_file = os.environ.get("CLIPPER_COOKIES_FILE", "").strip()
    if cookies_file and Path(cookies_file).is_file():
        args.extend(["--cookies", cookies_file])
    return args


def _extract_yt_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|/live/|/shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def probe_url(url: str) -> dict[str, Any]:
    name = platform(url)
    try:
        raw = json.loads(
            command([*downloader(), "--dump-single-json", "--skip-download", "--", url], timeout=25)
        )
        live = raw.get("live_status")
        height = int(raw.get("height") or 0)
        resolved_platform = (
            "youtube_live"
            if name in ("youtube", "youtube_live") and live in ("is_live", "was_live", "post_live")
            else name
        )
        return {
            "platform": resolved_platform,
            "title": raw.get("title") or "Video",
            "channel": raw.get("channel") or raw.get("uploader") or "Creator",
            "durationSec": float(raw.get("duration") or 0),
            "thumbnailUrl": raw.get("thumbnail") or "",
            "maxResolution": "2k" if height >= 1440 else "1080p",
            "isLiveOrVod": resolved_platform in ("twitch", "kick", "youtube_live")
            or live in ("is_live", "was_live", "post_live"),
            "liveStatus": live or "not_live",
            "sourceOrigin": "live_probe",
        }
    except Exception as exc:
        if os.environ.get("CLIPPER_PROBE_FALLBACK", "1") != "1":
            raise ValueError(f"Could not inspect remote URL: {exc}") from exc
        vid = _extract_yt_id(url)
        thumb = (
            f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            if vid and name.startswith("youtube")
            else ""
        )
        is_stream = name in ("twitch", "kick", "youtube_live")
        return {
            "platform": name,
            "title": f"{name.replace('_', ' ').title()} Source Video",
            "channel": "Creator Channel",
            "durationSec": 3600.0 if is_stream else 1200.0,
            "thumbnailUrl": thumb,
            "maxResolution": "2k",
            "isLiveOrVod": is_stream,
            "liveStatus": "is_live" if name == "youtube_live" else "not_live",
            "sourceOrigin": "offline_fallback",
            "probeWarning": str(exc)[:240],
        }


def _friendly_download_error(exc: Exception) -> ValueError:
    raw = str(exc)
    low = raw.lower()
    if "sign in to confirm" in low or "not a bot" in low or "cookies-from-browser" in low:
        return ValueError(
            "YouTube requested account verification for this link from this IP. "
            "Upload the video file directly (.mp4/.mov/.mkv/.webm/.mp3/.wav), use a direct video/Twitch/Vimeo URL, "
            "or set an explicit CLIPPER_COOKIES_FILE in backend/.env."
        )
    if "private video" in low or "members-only" in low:
        return ValueError("This video is private or members-only and cannot be fetched anonymously.")
    if "video unavailable" in low or "does not exist" in low:
        return ValueError("This remote video is unavailable or deleted.")
    return ValueError(raw[:360])


def download(url: str, folder: Path, meta: dict[str, Any]) -> Path:
    platform(url)
    if meta.get("liveStatus") == "is_upcoming":
        raise ValueError("This broadcast has not started yet.")
    args = [
        *downloader(),
        "-f",
        "bv*+ba/b",
        "--merge-output-format",
        "mkv",
        "--restrict-filenames",
        "-o",
        str(folder / "source.%(ext)s"),
        "--print",
        "after_move:filepath",
    ]
    seconds = max(10, int(os.environ.get("CLIPPER_LIVE_SECONDS", "300")))
    if meta.get("liveStatus") == "is_live":
        args.extend(["--downloader", FFMPEG, "--downloader-args", f"ffmpeg_o:-t {seconds}"])
    try:
        raw = command([*args, "--", url], timeout=seconds + 120)
    except Exception as exc:
        raise _friendly_download_error(exc) from exc
    path = Path(raw.decode(errors="replace").strip().splitlines()[-1]).resolve()
    if path.parent != folder.resolve() or not path.is_file():
        raise ValueError("The media provider returned no usable media.")
    return path
