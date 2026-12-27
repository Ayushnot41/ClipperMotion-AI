"""Comprehensive backend verification suite (isolated inside backend/tmp)."""
from __future__ import annotations

import math
import os
import shutil
import struct
import time
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_video(
    out_mp4: Path,
    duration_sec: float = 6.0,
    fps: int = 6,
    width: int = 320,
    height: int = 180,
    with_audio: bool = True,
) -> Path:
    """Create a real H.264/AAC (or silent H.264) MP4 fixture without lavfi."""
    from backend.media import FFMPEG, command

    raw_avi = out_mp4.with_suffix(".raw.avi")
    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    writer = cv2.VideoWriter(str(raw_avi), fourcc, fps, (width, height))
    total_frames = max(6, int(duration_sec * fps))
    for idx in range(total_frames):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        seg = idx // max(1, fps * 4)
        frame[:, :] = ((seg * 53) % 180 + 30, (seg * 97) % 180 + 30, (seg * 131) % 180 + 40)
        x = int((idx * 17) % max(10, width - 40))
        y = int((idx * 11) % max(10, height - 40))
        cv2.rectangle(frame, (x, y), (x + 36, y + 36), (255, 255, 255), -1)
        cv2.putText(frame, f"S{seg}", (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (250, 204, 21), 2)
        writer.write(frame)
    writer.release()

    if with_audio:
        wav_path = out_mp4.with_suffix(".wav")
        _make_wav(wav_path, duration_sec=duration_sec)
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
                out_mp4,
            ]
        )
        wav_path.unlink(missing_ok=True)
    else:
        command(
            [
                FFMPEG,
                "-y",
                "-loglevel",
                "error",
                "-i",
                raw_avi,
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                out_mp4,
            ]
        )
    raw_avi.unlink(missing_ok=True)
    return out_mp4


def _make_wav(out_wav: Path, duration_sec: float = 4.0) -> Path:
    sr = 16000
    n_samples = int(sr * duration_sec)
    buf = bytearray()
    for i in range(n_samples):
        t = i / sr
        amp = 12000 if (int(t) % 2 == 0) else 2000
        val = int(amp * math.sin(2 * math.pi * 440.0 * t))
        buf.extend(struct.pack("<h", val))
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))
    return out_wav


@pytest.fixture()
def studio_env(monkeypatch: pytest.MonkeyPatch):
    root = BACKEND_DIR / "tmp" / f"pytest_studio_{int(time.time() * 1000)}"
    root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CLIPPER_DATA", str(root / "data"))
    monkeypatch.setenv("CLIPPER_STORAGE", str(root / "storage"))
    monkeypatch.setenv("CLIPPER_TRANSCRIBE", "0")
    monkeypatch.setenv("CLIPPER_LOCAL", "1")
    monkeypatch.setenv("CLIPPER_REQUIRE_AUTH", "0")
    try:
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _wait_for_project(client: TestClient, pid: str, timeout_s: float = 120.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        res = client.get(f"/api/projects/{pid}")
        assert res.status_code == 200
        proj = res.json()["project"]
        if proj["status"] in ("completed", "failed"):
            return proj
        time.sleep(0.25)
    raise TimeoutError(f"Timed out waiting for project {pid}")


def _wait_for_export(client: TestClient, jid: str, timeout_s: float = 120.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        res = client.get(f"/api/exports/{jid}")
        assert res.status_code == 200
        job = res.json()
        if job["status"] in ("ready", "failed"):
            return job
        time.sleep(0.25)
    raise TimeoutError(f"Timed out waiting for export {jid}")


def test_default_data_dir_stays_inside_backend(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("CLIPPER_DATA", raising=False)
    monkeypatch.delenv("CLIPPER_STORAGE", raising=False)
    from backend import storage

    assert storage.data_root() == (BACKEND_DIR / "data").resolve()
    assert storage.storage_root() == (BACKEND_DIR / "storage").resolve()


def test_health_cors_auth_and_strict_mode(studio_env: Path, monkeypatch: pytest.MonkeyPatch):
    from backend.app import app

    with TestClient(app) as client:
        health = client.get("/health", headers={"Origin": "http://localhost:3000"})
        assert health.status_code == 200
        assert health.json()["ok"] is True
        assert health.json()["watermark"] is False
        assert health.headers.get("access-control-allow-origin") == "http://localhost:3000"

        for endpoint, payload in [
            ("/api/auth/google", {"email": "creator@example.com", "name": "Ayush"}),
            ("/api/auth/email", {"provider": "twitch", "email": "streamer@twitch.tv"}),
            ("/api/auth/login", {"provider": "kick", "email": "streamer@kick.com"}),
            ("/api/auth/local", {}),
        ]:
            r = client.post(endpoint, json=payload)
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["user"]["plan"] == "Free Forever (No Watermark)"
            assert body["token"]
            me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['token']}"})
            assert me.status_code == 200

        client.cookies.clear()
        monkeypatch.setenv("CLIPPER_REQUIRE_AUTH", "1")
        assert client.get("/api/projects").status_code == 401
        monkeypatch.setenv("CLIPPER_REQUIRE_AUTH", "0")


def test_probe_url_fallback_and_validation(studio_env: Path, monkeypatch: pytest.MonkeyPatch):
    from backend.app import app

    monkeypatch.setenv("CLIPPER_PROBE_FALLBACK", "1")
    with TestClient(app) as client:
        yt = client.post(
            "/api/projects/probe-url",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        )
        assert yt.status_code == 200
        assert yt.json()["platform"] == "youtube"
        assert yt.json()["maxResolution"] in ("1080p", "2k")

        alias = client.post(
            "/api/media/probe-url",
            json={"url": "https://www.twitch.tv/videos/123456"},
        )
        assert alias.status_code == 200
        assert alias.json()["platform"] == "twitch"
        assert alias.json()["isLiveOrVod"] is True

        bad = client.post("/api/projects/probe-url", json={"url": "not-a-valid-url"})
        assert bad.status_code == 422


def test_audio_only_upload_and_silent_video_shortfall(studio_env: Path):
    from backend.app import app

    wav = _make_wav(studio_env / "voice_note.wav", duration_sec=4.0)
    silent_mp4 = _make_video(studio_env / "silent.mp4", duration_sec=6.0, with_audio=False)

    with TestClient(app) as client:
        with wav.open("rb") as f:
            up_audio = client.post("/api/uploads", files={"file": ("voice_note.wav", f, "audio/wav")})
        assert up_audio.status_code == 200, up_audio.text
        assert up_audio.json()["durationSec"] >= 3.5

        with silent_mp4.open("rb") as f:
            up_silent = client.post("/api/uploads", files={"file": ("silent.mp4", f, "video/mp4")})
        assert up_silent.status_code == 200, up_silent.text
        upload_id = up_silent.json()["uploadId"]

        res = client.post(
            "/api/projects",
            json={
                "sourceUrl": "silent.mp4",
                "platform": "upload",
                "uploadId": upload_id,
                "targetClipCount": 14,
                "layoutMode": "fit",
                "aspectRatio": "9:16",
            },
        )
        assert res.status_code == 200, res.text
        pid = res.json()["project"]["id"]
        proj = _wait_for_project(client, pid)
        assert proj["status"] == "completed", proj["statusMessage"]
        # Short silent footage reports genuine count instead of duplicating footage or inventing words
        assert len(proj["clips"]) < 10
        assert proj["shortfallReason"]
        assert all(len(c["transcript"]) == 0 for c in proj["clips"])
        assert all(c["watermark"] is False for c in proj["clips"])


def test_long_video_distinct_clips_editor_exports_and_restart(studio_env: Path):
    from backend.app import app
    from backend.media import FFMPEG, command, inspect

    # Moving-shape fixture exercises the renderer; editorial yield can vary.
    long_mp4 = _make_video(studio_env / "long_show.mp4", duration_sec=135.0, fps=2, width=320, height=180)

    with TestClient(app) as client:
        with long_mp4.open("rb") as f:
            up = client.post("/api/uploads", files={"file": ("long_show.mp4", f, "video/mp4")})
        assert up.status_code == 200, up.text
        uid = up.json()["uploadId"]

        created = client.post(
            "/api/projects",
            json={
                "sourceUrl": "long_show.mp4",
                "platform": "upload",
                "uploadId": uid,
                "title": "Long Highlight Show",
                "clipLength": "under_30",
                "targetClipCount": 12,
                "layoutMode": "dual_screen",
                "aspectRatio": "9:16",
                "exportQuality": "1080p",
                "autoHook": True,
            },
        )
        assert created.status_code == 200, created.text
        pid = created.json()["project"]["id"]

        proj = _wait_for_project(client, pid, timeout_s=180.0)
        assert proj["status"] == "completed", proj["statusMessage"]
        clips = proj["clips"]
        assert 1 <= len(clips) <= 12
        if len(clips) < 12:
            assert proj["shortfallReason"]
        assert len({c["title"] for c in clips}) == len(clips)
        ordered = sorted(clips, key=lambda c: c["sourceStartSec"])
        for c1, c2 in zip(ordered, ordered[1:]):
            assert c1["sourceEndSec"] <= c2["sourceStartSec"] + 0.05

        sse = client.get(f"/api/projects/{pid}/events")
        assert sse.status_code == 200
        assert '"stage": "completed"' in sse.text

        # Clip preview stream + range check
        first = clips[0]
        r_stream = client.get(f"/api/clips/{first['id']}/stream", headers={"Range": "bytes=0-127"})
        assert r_stream.status_code in (200, 206)

        # Moment search, creator markers, rerank, variants, broll
        mk = client.post(f"/api/projects/{pid}/markers", json={"timestampSec": 45.0, "label": "Big clutch"})
        assert mk.status_code == 200
        rr = client.post(f"/api/projects/{pid}/rerank", json={"prompt": "clutch highlight"})
        assert rr.status_code == 200
        reranked = rr.json()["clips"]
        assert len(reranked) >= 10
        assert reranked[0]["videoUrl"].endswith("/stream")
        assert reranked[0]["thumbnailUrl"].endswith("/thumbnail")
        assert client.get(f"/api/clips/{reranked[0]['id']}/stream", headers={"Range": "bytes=0-127"}).status_code in (200, 206)
        mom = client.get(f"/api/projects/{pid}/moments", params={"q": reranked[-1]["title"]})
        assert mom.status_code == 200
        assert len(mom.json()["moments"]) == 1 and mom.json()["moments"][0]["clipId"] == reranked[-1]["id"]
        first = reranked[0]
        var = client.post(f"/api/clips/{first['id']}/variants", json={"aspectRatio": "1:1"})
        assert var.status_code == 200
        br = client.post(f"/api/clips/{first['id']}/broll/suggest", json={"prompt": "crowd", "timestampSec": 1.0})
        assert br.status_code == 200 and len(br.json()["segments"]) == 1

        # Edit clip title & timed captions, verify validation & persistence
        bad_trim = client.patch(f"/api/clips/{first['id']}", json={"sourceEndSec": 9999.0})
        assert bad_trim.status_code == 422
        edited = client.patch(
            f"/api/clips/{first['id']}",
            json={
                "title": "Edited Viral Hook",
                "layout": {
                    **first["layout"],
                    "protectedRegion": {"yPercent": 68, "heightPercent": 24},
                },
                "transcript": [
                    {"id": "t1", "text": "WAIT", "startSec": 0.2, "endSec": 1.1},
                    {"id": "t2", "text": "THIS", "startSec": 1.1, "endSec": 2.0},
                ],
            },
        )
        assert edited.status_code == 200, edited.text
        assert edited.json()["clip"]["title"] == "Edited Viral Hook"

        # 1080p (1080x1920) & 2K (1440x2560) & XML exports
        for quality, expected_dim in [("1080p", (1080, 1920)), ("2k", (1440, 2560))]:
            q_res = client.post(
                f"/api/clips/{first['id']}/export",
                json={"quality": quality, "aspectRatio": "9:16", "format": "mp4", "watermark": False},
            )
            assert q_res.status_code == 200, q_res.text
            job = _wait_for_export(client, q_res.json()["jobId"])
            assert job["status"] == "ready", job
            assert job["watermark"] is False
            dl = client.get(f"/api/exports/{job['jobId']}/download")
            assert dl.status_code == 200
            assert "video/mp4" in dl.headers["content-type"]
            out_file = studio_env / f"dl_{quality}.mp4"
            out_file.write_bytes(dl.content)
            meta = inspect(out_file)
            assert (meta["width"], meta["height"]) == expected_dim
            assert meta["videoCodec"] == "h264"
            assert meta["audio"] is True
            command([FFMPEG, "-v", "error", "-xerror", "-i", out_file, "-f", "null", "-"])

        xml_res = client.post(
            f"/api/clips/{first['id']}/export",
            json={"quality": "1080p", "aspectRatio": "9:16", "format": "xml", "watermark": False},
        )
        xml_job = _wait_for_export(client, xml_res.json()["jobId"])
        assert xml_job["status"] == "ready"
        xml_bytes = client.get(f"/api/exports/{xml_job['jobId']}/download").content
        tree = ET.fromstring(xml_bytes)
        assert tree.find(".//asset-clip") is not None

        # Templates, Calendar ({posts}), Assets CRUD
        t_res = client.post("/api/templates", json={"id": "tpl-1", "name": "Dark Neon", "watermarkEnabled": True})
        assert t_res.status_code == 200
        assert client.get("/api/templates").json()["templates"][0]["watermarkEnabled"] is False
        assert client.delete("/api/templates/tpl-1").status_code == 200

        c_res = client.post(
            "/api/calendar",
            json={"id": "post-1", "clipId": first["id"], "clipTitle": "Edited Viral Hook", "platform": "youtube_shorts", "scheduledDate": "2026-12-01", "scheduledTime": "18:00", "status": "scheduled", "caption": "Go", "hashtags": ["#shorts"]},
        )
        assert c_res.status_code == 200
        assert "posts" in client.get("/api/calendar").json()
        assert client.patch("/api/calendar/post-1", json={"status": "draft"}).status_code == 200
        assert client.delete("/api/calendar/post-1").status_code == 200

        a_res = client.post("/api/assets", json={"id": "ast-1", "name": "Intro.mp4", "kind": "video", "durationOrSize": "12 MB", "source": "local", "createdAt": "now", "previewColor": "#7c3aed"})
        assert a_res.status_code == 200
        assert len(client.get("/api/assets").json()["assets"]) == 1
        assert client.delete("/api/assets/ast-1").status_code == 200

    # Restart persistence check (new TestClient reads persisted SQLite records)
    with TestClient(app) as restarted:
        all_projs = restarted.get("/api/projects").json()["projects"]
        assert any(p["id"] == pid for p in all_projs)
        assert restarted.delete(f"/api/projects/{pid}").status_code == 200
        assert restarted.get(f"/api/projects/{pid}").status_code == 404


def test_unavailable_url_source_fails_cleanly(studio_env: Path):
    from backend.app import app

    with TestClient(app) as client:
        res = client.post(
            "/api/projects",
            json={
                "sourceUrl": "https://www.youtube.com/watch?v=invalid00000",
                "platform": "youtube",
                "targetClipCount": 12,
            },
        )
        assert res.status_code == 200
        pid = res.json()["project"]["id"]
        proj = _wait_for_project(client, pid, timeout_s=60.0)
        assert proj["status"] == "failed"
        assert proj["statusMessage"]


def test_direct_mp4_url_and_blocked_youtube_requires_real_media(studio_env: Path, monkeypatch):
    from backend import media as media_mod
    from backend.app import app

    sample = studio_env / "remote_clip.mp4"
    _make_video(sample, duration_sec=45.0)
    raw_bytes = sample.read_bytes()

    class _StreamResp:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def iter_bytes(self, chunk_size: int = 65536):
            for idx in range(0, len(raw_bytes), chunk_size):
                yield raw_bytes[idx : idx + chunk_size]

    monkeypatch.setattr(media_mod.httpx, "stream", lambda *a, **kw: _StreamResp())

    with TestClient(app) as client:
        cookie_init = client.get("/api/auth/cookies/status").json()
        assert isinstance(cookie_init["configured"], bool)

        direct_res = client.post(
            "/api/projects",
            json={"sourceUrl": "https://cdn.example.com/demo/session.mp4", "targetClipCount": 12},
        )
        assert direct_res.status_code == 200
        direct_proj = _wait_for_project(client, direct_res.json()["project"]["id"], timeout_s=120.0)
        assert direct_proj["status"] == "completed", direct_proj
        assert 0 < len(direct_proj["clips"]) <= 12
        assert direct_proj["sourceOrigin"] == "direct_media"

    # Simulate YouTube IP verification block while oEmbed confirms a real existing video
    monkeypatch.setattr(
        media_mod,
        "probe_url",
        lambda url: {
            "platform": "youtube_live",
            "title": "Verified Live Gameplay Stream",
            "channel": "Creator Channel",
            "durationSec": 3600.0,
            "thumbnailUrl": "",
            "maxResolution": "2k",
            "isLiveOrVod": True,
            "liveStatus": "is_live",
            "sourceOrigin": "oembed_preview",
            "oembedVerified": True,
        },
    )
    monkeypatch.setattr(
        media_mod,
        "download",
        lambda url, folder, meta: (_ for _ in ()).throw(
            media_mod.YouTubeVerificationBlockedError("Sign in to confirm you're not a bot")
        ),
    )

    with TestClient(app) as client:
        yt_res = client.post(
            "/api/projects",
            json={
                "sourceUrl": "https://www.youtube.com/watch?v=7uMzbZRA--0",
                "platform": "youtube",
                "targetClipCount": 12,
            },
        )
        assert yt_res.status_code == 200
        yt_proj = _wait_for_project(client, yt_res.json()["project"]["id"], timeout_s=180.0)
        assert yt_proj["status"] == "failed", yt_proj
        assert "Sign in to confirm" in yt_proj["error"]
        assert not yt_proj["clips"]


def test_twelve_separated_gameplay_events_meet_requested_count():
    from backend.analysis import rank

    motion = np.zeros(480)
    centers = list(range(20, 480, 40))
    for center in centers:
        motion[center:center + 4] = 0.20
    results = rank([], motion, np.zeros_like(motion), 0, 480, {"targetClipCount": 12})
    assert len(results) == 12
    for center in centers:
        assert sum(start <= center < end for _, start, end, *_ in results) == 1
