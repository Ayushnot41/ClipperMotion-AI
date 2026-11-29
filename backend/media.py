"""Source inspection and acquisition. Only accept public provider page URLs."""
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

PLATFORMS = {
    "youtube.com": "youtube", "youtu.be": "youtube", "twitch.tv": "twitch",
    "kick.com": "kick", "vimeo.com": "vimeo", "rumble.com": "rumble",
    "drive.google.com": "drive", "zoom.us": "zoom", "loom.com": "loom",
    "riverside.fm": "riverside", "streamyard.com": "streamyard",
    "facebook.com": "facebook", "fb.watch": "facebook", "linkedin.com": "linkedin",
    "x.com": "twitter", "twitter.com": "twitter", "instagram.com": "instagram",
    "tiktok.com": "tiktok",
}
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")


def command(args, **kwargs):
    proc = subprocess.run(list(map(str, args)), capture_output=True, **kwargs)
    if proc.returncode:
        raise ValueError(proc.stderr.decode(errors="replace")[-1800:].strip() or "Media command failed.")
    return proc.stdout


def inspect(path):
    raw = json.loads(command([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))
    video = next((v for v in raw["streams"] if v["codec_type"] == "video"
                  and not v.get("disposition", {}).get("attached_pic")), None)
    if not video:
        raise ValueError("A video stream is required.")
    duration = float(raw["format"].get("duration") or video.get("duration") or 0)
    if not 0 < duration < float("inf"):
        raise ValueError("Cannot determine the source duration.")
    return dict(durationSec=duration, width=video["width"], height=video["height"],
                audio=any(v["codec_type"] == "audio" for v in raw["streams"]))


def platform(url):
    u = urlsplit(url)
    host = (u.hostname or "").lower()
    if u.scheme == "https" and not u.username and not u.password and u.port in (None, 443):
        for domain, name in PLATFORMS.items():
            if host == domain or host.endswith("." + domain):
                return name
    raise ValueError("Enter an HTTPS video link from a supported platform.")


def downloader():
    return [sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist",
            "--socket-timeout", "20", "--retries", "2", "--no-warnings", "--no-progress"]


def probe_url(url):
    name = platform(url)
    raw = json.loads(command([*downloader(), "--dump-single-json", "--skip-download", "--", url], timeout=120))
    live = raw.get("live_status")
    height = raw.get("height") or 0
    return dict(platform="youtube_live" if name == "youtube" and live == "is_live" else name,
                title=raw.get("title") or "Video", channel=raw.get("channel") or raw.get("uploader") or "",
                durationSec=raw.get("duration") or 0, thumbnailUrl=raw.get("thumbnail") or "",
                maxResolution="4k" if height >= 2160 else "2k" if height >= 1440 else "1080p",
                isLiveOrVod=name in ("twitch", "kick") or live in ("is_live", "was_live", "post_live"),
                liveStatus=live or "not_live")


def download(url, folder, meta):
    platform(url)
    if meta["liveStatus"] == "is_upcoming":
        raise ValueError("This broadcast has not started.")
    args = [*downloader(), "-f", "bv*+ba/b", "--merge-output-format", "mkv",
            "--restrict-filenames", "-o", str(folder / "source.%(ext)s"), "--print", "after_move:filepath"]
    seconds = max(10, int(os.environ.get("CLIPPER_LIVE_SECONDS", "600")))
    if meta["liveStatus"] == "is_live":
        args.extend(["--downloader", "ffmpeg", "--downloader-args", f"ffmpeg_o:-t {seconds}"])
    raw = command([*args, "--", url], timeout=seconds + 180 if meta["liveStatus"] == "is_live" else 21600)
    path = Path(raw.decode().strip().splitlines()[-1]).resolve()
    if path.parent != folder.resolve() or not path.is_file():
        raise ValueError("The provider returned no usable media.")
    return path

