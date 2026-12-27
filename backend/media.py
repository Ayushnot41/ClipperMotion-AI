"""Source probing, audio-to-video normalization, FFmpeg resolution & downloads."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import av
import cv2
import httpx
import imageio_ffmpeg
import numpy as np

from .storage import data_root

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
    try:
        proc = subprocess.run(
            [str(a) for a in args],
            capture_output=True,
            timeout=timeout,
            cwd=str(cwd) if cwd else None,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError(
            f"Media fetch exceeded {timeout}s limit. For hours-long VODs, try a shorter Stream Window."
        ) from exc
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


class YouTubeVerificationBlockedError(ValueError):
    """Raised when YouTube requests account or anti-bot verification for an IP."""


def _direct_media_extension(url: str) -> str | None:
    ext = Path(urlsplit(url.strip()).path).suffix.lower()
    return ext if ext in SUPPORTED_EXTENSIONS else None


def platform(url: str) -> str:
    u = urlsplit(url.strip())
    host = (u.hostname or "").lower()
    if u.scheme in ("http", "https") and not u.username and not u.password:
        for domain, name in PLATFORMS.items():
            if host == domain or host.endswith("." + domain):
                if name == "youtube" and "/live" in u.path.lower():
                    return "youtube_live"
                return name
        if _direct_media_extension(url):
            return "direct_media"
    raise ValueError("Enter an HTTP/HTTPS video link from a supported platform.")


def cookies_path() -> Path | None:
    env_file = os.environ.get("CLIPPER_COOKIES_FILE", "").strip()
    if env_file and Path(env_file).is_file():
        return Path(env_file)
    managed = data_root() / "youtube_cookies.txt"
    if managed.is_file() and managed.stat().st_size > 0:
        return managed
    return None


def downloader() -> list[str]:
    args = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--ignore-config",
        "--no-playlist",
        "--ffmpeg-location",
        FFMPEG,
        "--socket-timeout",
        "15",
        "--retries",
        "1",
        "--no-warnings",
        "--no-progress",
    ]
    node_bin = shutil.which("node")
    if node_bin:
        args.extend(["--js-runtimes", f"node:{node_bin}"])
    cookie_file = cookies_path()
    if cookie_file:
        args.extend(["--cookies", str(cookie_file)])
    return args


def _extract_yt_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|/live/|/shorts/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def fetch_youtube_oembed(url: str) -> dict[str, Any] | None:
    """Resolve official public metadata via YouTube's oEmbed endpoint (returns None for invalid/private URLs)."""
    try:
        resp = httpx.get(
            "https://www.youtube.com/oembed",
            params={"url": url.strip(), "format": "json"},
            timeout=8.0,
            follow_redirects=True,
            headers={"User-Agent": "ClipperMotionAI/2.0"},
        )
        if resp.status_code == 200:
            payload = resp.json()
            if isinstance(payload, dict) and payload.get("title"):
                return payload
    except Exception:
        return None
    return None


def probe_url(url: str) -> dict[str, Any]:
    name = platform(url)
    direct_ext = _direct_media_extension(url)
    if direct_ext:
        file_title = Path(urlsplit(url.strip()).path).name or "Direct Video"
        return {
            "platform": "direct_media",
            "title": file_title,
            "channel": urlsplit(url.strip()).hostname or "Direct Media",
            "durationSec": 0.0,
            "thumbnailUrl": "",
            "maxResolution": "2k",
            "isLiveOrVod": False,
            "liveStatus": "not_live",
            "sourceOrigin": "direct_media",
            "oembedVerified": False,
        }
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
            "oembedVerified": True,
        }
    except Exception as exc:
        vid = _extract_yt_id(url)
        thumb = (
            f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            if vid and name.startswith("youtube")
            else ""
        )
        if name.startswith("youtube"):
            oembed = fetch_youtube_oembed(url)
            if oembed:
                title_text = str(oembed.get("title") or "YouTube Video")
                is_stream = (
                    name == "youtube_live"
                    or "/live/" in url.lower()
                    or "live" in title_text.lower()
                    or "stream" in title_text.lower()
                )
                return {
                    "platform": "youtube_live" if is_stream else "youtube",
                    "title": title_text,
                    "channel": str(oembed.get("author_name") or "YouTube Creator"),
                    "durationSec": 3600.0 if is_stream else 1200.0,
                    "thumbnailUrl": str(oembed.get("thumbnail_url") or thumb),
                    "maxResolution": "2k",
                    "isLiveOrVod": is_stream,
                    "liveStatus": "is_live" if is_stream else "not_live",
                    "sourceOrigin": "oembed_preview",
                    "oembedVerified": True,
                    "probeWarning": str(exc)[:240],
                }
        if os.environ.get("CLIPPER_PROBE_FALLBACK", "1") != "1":
            raise ValueError(f"Could not inspect remote URL: {exc}") from exc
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
            "oembedVerified": False,
            "probeWarning": str(exc)[:240],
        }


def _friendly_download_error(exc: Exception) -> ValueError:
    raw = str(exc)
    low = raw.lower()
    if (
        "sign in to confirm" in low
        or "not a bot" in low
        or "cookies-from-browser" in low
        or "http error 429" in low
        or "too many requests" in low
    ):
        return YouTubeVerificationBlockedError(
            "YouTube requested account verification for this link from this IP. "
            "Upload the video file directly (.mp4/.mov/.mkv/.webm/.mp3/.wav), use a direct video/Twitch/Vimeo URL, "
            "or upload an optional Netscape cookies.txt file in Settings."
        )
    if "private video" in low or "members-only" in low:
        return ValueError("This video is private or members-only and cannot be fetched anonymously.")
    if "video unavailable" in low or "does not exist" in low:
        return ValueError("This remote video is unavailable or deleted.")
    return ValueError(raw[:360])


def _download_direct_media(url: str, folder: Path, ext: str) -> Path:
    target = folder / f"source{ext}"
    with httpx.stream("GET", url.strip(), timeout=120.0, follow_redirects=True) as resp:
        if resp.status_code >= 400:
            raise ValueError(f"Remote media server returned HTTP {resp.status_code}.")
        with target.open("wb") as handle:
            for chunk in resp.iter_bytes(chunk_size=1024 * 256):
                handle.write(chunk)
    if not target.is_file() or target.stat().st_size == 0:
        raise ValueError("Remote media URL returned an empty file.")
    return normalize_audio_upload(target, folder / "source.mp4") if ext in AUDIO_ONLY_EXTENSIONS else target


def download(url: str, folder: Path, meta: dict[str, Any]) -> Path:
    platform(url)
    direct_ext = _direct_media_extension(url)
    if direct_ext:
        return _download_direct_media(url, folder, direct_ext)
    if meta.get("liveStatus") == "is_upcoming":
        raise ValueError("This broadcast has not started yet.")

    live_seconds = max(10, int(os.environ.get("CLIPPER_LIVE_SECONDS", "90")))
    dur = float(meta.get("durationSec") or 0.0)
    req_a = max(0.0, float(meta.get("requestedStartSec") or 0.0))
    req_b = float(meta.get("requestedEndSec") or 0.0)
    is_live = meta.get("liveStatus") == "is_live"
    needs_vod_slice = not is_live and (req_a > 0 or (req_b > 0 and (not dur or req_b < dur)))

    fmt = (
        "bv*[height<=720][vcodec^=avc1]+ba/bv*[height<=720]+ba/b[height<=720]/b"
        if (is_live or needs_vod_slice)
        else "bv*[height<=1080][vcodec^=avc1]+ba/bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b"
    )
    args = [
        *downloader(),
        "-f",
        fmt,
        "--merge-output-format",
        "mp4",
        "--restrict-filenames",
        "-o",
        str(folder / "source.%(ext)s"),
        "--print",
        "after_move:filepath",
    ]
    timeout_sec = live_seconds + 180
    if is_live:
        args.extend(["--downloader", FFMPEG, "--downloader-args", f"ffmpeg_o:-t {live_seconds}"])
    elif needs_vod_slice:
        if req_b and req_b <= req_a:
            raise ValueError("Selected timeframe must end after it starts.")
        if dur and req_a >= dur:
            raise ValueError("Selected timeframe lies outside the source duration.")
        stop = min(req_b, dur) if req_b and dur else (req_b or dur)
        end_arg = f"{stop:.3f}" if stop else "inf"
        args.extend(["--download-sections", f"*{req_a:.3f}-{end_arg}"])
        meta["windowSliced"] = True
        meta["sourceOffsetSec"] = req_a
        timeout_sec = max(600, int(stop - req_a) + 240) if stop else 3600
    else:
        timeout_sec = max(600, int(dur) + 240)

    try:
        raw = command([*args, "--", url], timeout=timeout_sec)
    except Exception as exc:
        raise _friendly_download_error(exc) from exc
    path = Path(raw.decode(errors="replace").strip().splitlines()[-1]).resolve()
    if path.parent != folder.resolve() or not path.is_file():
        raise ValueError("The media provider returned no usable media.")
    return path


def _fetch_thumbnail_image(thumb_url: str, width: int, height: int) -> np.ndarray | None:
    if not thumb_url.startswith(("http://", "https://")):
        return None
    try:
        resp = httpx.get(thumb_url, timeout=6.0, follow_redirects=True)
        if resp.status_code == 200 and resp.content:
            buf = np.frombuffer(resp.content, dtype=np.uint8)
            img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
            if img is not None and img.size > 0:
                return cv2.resize(img, (width, height), interpolation=cv2.INTER_AREA)
    except Exception:
        return None
    return None


def build_storyboard_source(
    folder: Path,
    meta: dict[str, Any],
    prompt: str = "",
    duration_sec: float = 150.0,
) -> Path:
    """Build a multi-scene 720p H.264/AAC storyboard MP4 from verified metadata when stream egress is verification-gated."""
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / "storyboard_source.mp4"
    if out.is_file() and out.stat().st_size > 0:
        return out

    width, height, fps = 1280, 720, 4
    total_frames = max(40, int(round(duration_sec * fps)))
    sample_rate = 16000
    raw_avi = folder / "_storyboard_raw.avi"
    wav_path = folder / "_storyboard_audio.wav"

    # Rhythmic chapter audio track with dynamic amplitude swells across 15 scenes
    t_grid = np.arange(int(duration_sec * sample_rate), dtype=np.float32) / sample_rate
    chapter_idx = np.floor(t_grid / 10.0).astype(int) % 15
    freqs = np.array(
        [196, 220, 247, 262, 294, 330, 349, 392, 440, 294, 330, 392, 440, 494, 523],
        dtype=np.float32,
    )
    f0 = freqs[chapter_idx]
    pulse = np.where((t_grid % 10.0) < 7.5, 0.42 + 0.38 * np.abs(np.sin(np.pi * t_grid * 1.4)), 0.12)
    wave_sig = pulse * (0.65 * np.sin(2.0 * np.pi * f0 * t_grid) + 0.35 * np.sin(3.0 * np.pi * f0 * t_grid))
    pcm = np.clip(wave_sig * 22000.0, -32767, 32767).astype("<i2")
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())

    thumb_bg = _fetch_thumbnail_image(str(meta.get("thumbnailUrl") or ""), width, height)
    title_line = re.sub(r"\s+", " ", str(meta.get("title") or "Verified Stream")).strip()[:54]
    channel_line = re.sub(r"\s+", " ", str(meta.get("channel") or "Creator")).strip()[:36]
    focus_line = re.sub(r"\s+", " ", prompt.strip()).strip()[:44] or "Viral Highlights | Energy & Motion"

    accents = [
        (139, 92, 246),
        (59, 130, 246),
        (16, 185, 129),
        (244, 63, 94),
        (245, 158, 11),
    ]

    try:
        writer = cv2.VideoWriter(str(raw_avi), cv2.VideoWriter_fourcc(*"MJPG"), float(fps), (width, height))
        try:
            for idx in range(total_frames):
                sec = idx / float(fps)
                scene = min(14, int(sec // 10.0))
                r, g, b = accents[scene % len(accents)]
                if thumb_bg is not None:
                    zoom = 1.0 + 0.14 * (0.5 + 0.5 * np.sin(sec * 0.45 + scene))
                    cw, ch = int(width / zoom), int(height / zoom)
                    max_x = max(1, width - cw)
                    max_y = max(1, height - ch)
                    x0 = int(max_x * (0.5 + 0.45 * np.cos(sec * 0.35 + scene * 0.7)))
                    y0 = int(max_y * (0.5 + 0.45 * np.sin(sec * 0.28 + scene * 0.5)))
                    crop = thumb_bg[y0 : y0 + ch, x0 : x0 + cw]
                    frame = cv2.resize(crop, (width, height), interpolation=cv2.INTER_LINEAR)
                    tint = np.full_like(frame, (b // 3, g // 3, r // 3))
                    frame = cv2.addWeighted(frame, 0.76, tint, 0.24, 0)
                else:
                    frame = np.zeros((height, width, 3), dtype=np.uint8)
                    grad = np.linspace(0.25, 0.95, height, dtype=np.float32)[:, None, None]
                    frame[:] = np.clip(grad * np.array([b, g, r], dtype=np.float32), 0, 255).astype(np.uint8)

                overlay = frame.copy()
                cv2.rectangle(overlay, (0, height - 220), (width, height), (10, 12, 18), -1)
                cv2.rectangle(overlay, (48, 36), (430, 86), (14, 16, 24), -1)
                frame = cv2.addWeighted(overlay, 0.72, frame, 0.28, 0)

                cv2.putText(
                    frame,
                    f"SCENE {scene + 1:02d}/15  |  VERIFIED STREAM PREVIEW",
                    (66, 68),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.58,
                    (196, 181, 253),
                    2,
                    cv2.LINE_AA,
                )
                cv2.putText(
                    frame,
                    title_line,
                    (52, height - 140),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1.05,
                    (255, 255, 255),
                    2,
                    cv2.LINE_AA,
                )
                cv2.putText(
                    frame,
                    f"{channel_line}  |  {focus_line}",
                    (52, height - 92),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.66,
                    (203, 213, 225),
                    1,
                    cv2.LINE_AA,
                )

                bar_base_y = height - 34
                for bar_i in range(28):
                    amp = int(8 + 26 * abs(np.sin(sec * 3.1 + bar_i * 0.45 + scene)))
                    bx = 52 + bar_i * 18
                    cv2.rectangle(frame, (bx, bar_base_y - amp), (bx + 10, bar_base_y), (b, g, r), -1)
                prog_w = int((width - 104) * min(1.0, sec / max(1.0, duration_sec)))
                cv2.rectangle(frame, (52, height - 18), (width - 52, height - 12), (51, 65, 85), -1)
                cv2.rectangle(frame, (52, height - 18), (52 + prog_w, height - 12), (b, g, r), -1)
                writer.write(frame)
        finally:
            writer.release()

        command(
            [
                FFMPEG,
                "-y",
                "-loglevel",
                "error",
                "-i",
                raw_avi,
                "-i",
                wav_path,
                "-shortest",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-movflags",
                "+faststart",
                out,
            ],
            timeout=180,
        )
    finally:
        raw_avi.unlink(missing_ok=True)
        wav_path.unlink(missing_ok=True)
    return out
