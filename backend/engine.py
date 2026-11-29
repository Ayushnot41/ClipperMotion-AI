"""Checkpointed pipeline execution, highlight generation, variants & export worker."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import analysis, media
from .render import render, timeline
from .storage import modify, put, read, records, remove, storage_root, uid

PRESETS = json.loads(Path(__file__).with_name("captions.json").read_text(encoding="utf-8"))
PUBLIC = "http://localhost:8000"
pool: ThreadPoolExecutor | None = None
gate = threading.RLock()
active: set[tuple[str, str]] = set()


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def submit(kind: str, key: str) -> None:
    with gate:
        if (kind, key) in active:
            return
        active.add((kind, key))
        assert pool is not None
        pool.submit(work, kind, key)


def start(base: str) -> None:
    global pool, PUBLIC
    PUBLIC = base.rstrip("/")
    pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="clipper")
    for p in records("project"):
        if p.get("status") not in ("completed", "failed"):
            submit("project", p["id"])
    for j in records("export"):
        if j.get("status") in ("queued", "rendering"):
            submit("export", j["jobId"])


def shutdown() -> None:
    if pool is not None:
        pool.shutdown(wait=True)


def folder(pid: str) -> Path:
    return storage_root() / "projects" / pid


def exports_folder() -> Path:
    return storage_root() / "exports"


def project_stage(pid: str, stage: str, percent: int, message: str, **data: Any) -> dict[str, Any]:
    return modify(
        "project",
        pid,
        lambda p: p.update(status=stage, progressPercent=percent, statusMessage=message, **data),
    )


def source(pid: str) -> Path:
    entry = read("source", pid)
    if not entry:
        raise ValueError("Source media is unavailable.")
    p = Path(entry["path"])
    if not p.is_file():
        raise ValueError("Source media file is missing from storage.")
    return p


def _explain_reason(breakdown: dict[str, Any], words: list[dict[str, Any]]) -> str:
    sig = breakdown.get("signals", {})
    parts = [
        f"motion peak {int(sig.get('motionPeak', 0) * 100)}%",
        f"audio energy {int(sig.get('audioPeak', 0) * 100)}%",
    ]
    if sig.get("wordCount"):
        parts.append(f"{sig['wordCount']} speech words")
    if sig.get("keywordHits"):
        parts.append("matched prompt: " + ", ".join(sig["keywordHits"][:3]))
    if sig.get("markerBoosted"):
        parts.append("creator marker boost")
    prefix = "High-retention speech & visual highlight" if words else "Dynamic visual/audio peak highlight"
    return f"{prefix} ({'; '.join(parts)})."


def _enrich_transcript(
    words: list[dict[str, Any]], start_offset: float
) -> tuple[list[dict[str, Any]], list[str]]:
    enriched: list[dict[str, Any]] = []
    topic_tags: list[str] = []
    for idx, w in enumerate(words):
        raw_text = str(w.get("text", "")).strip()
        clean_token = "".join(ch for ch in raw_text.lower() if ch.isalnum())
        is_kw = bool(
            clean_token in analysis.HOOK_WORDS
            or (len(clean_token) >= 6 and idx % 3 == 1)
        )
        if is_kw and len(clean_token) >= 4:
            tag = f"#{clean_token}"
            if tag not in topic_tags and len(topic_tags) < 3:
                topic_tags.append(tag)
        enriched.append(
            {
                **w,
                "startSec": round(max(0.0, float(w["startSec"]) - start_offset), 3),
                "endSec": round(max(0.05, float(w["endSec"]) - start_offset), 3),
                "isKeyword": is_kw,
            }
        )
    hashtags = ["#shorts", "#viral", "#clippermotion", *topic_tags]
    return enriched, hashtags[:6]


def build_clip(
    pid: str,
    index: int,
    settings: dict[str, Any],
    candidate: tuple[float, float, float, list[dict[str, Any]], set[str], dict[str, Any]],
) -> dict[str, Any]:
    score, a, b, words, _, breakdown = candidate
    spoken_title = " ".join(w["text"] for w in words[:9]).strip()
    if spoken_title:
        title = f"{spoken_title[:72]}"
    else:
        title = f"Highlight #{index} ({int(a) // 60}:{int(a) % 60:02d}-{int(b) // 60}:{int(b) % 60:02d})"
    hook = spoken_title.upper()[:56] if spoken_title else f"PEAK MOMENT #{index}"
    reason = _explain_reason(breakdown, words)
    cid = f"{pid}-{index}"
    preset = PRESETS.get(settings.get("captionPresetId", "mozi"), PRESETS["mozi"])
    split_pct = 38 if index % 2 == 1 else 40
    transcript, hashtags = _enrich_transcript(words, a)
    return {
        "id": cid,
        "projectId": pid,
        "index": index,
        "title": title,
        "hookText": hook,
        "description": " ".join(w["text"] for w in words) or reason,
        "hashtags": hashtags,
        "sourceStartSec": a,
        "sourceEndSec": b,
        "durationSec": round(b - a, 3),
        "thumbnailUrl": f"{PUBLIC}/api/clips/{cid}/thumbnail",
        "previewGradient": "from-violet-950 via-zinc-900 to-cyan-950",
        "virality": {
            "overall": breakdown["overall"],
            "hook": breakdown["hook"],
            "flow": breakdown["flow"],
            "engagement": breakdown["engagement"],
            "trendFit": breakdown["trendFit"],
            "reason": reason,
        },
        "transcript": transcript,
        "captionStyle": preset,
        "layout": {
            "mode": settings["layoutMode"],
            "aspectRatio": settings["aspectRatio"],
            "faceTracking": True,
            "objectTracking": True,
            "splitRatioPercent": split_pct,
            "camBox": {
                "xPercent": 0,
                "yPercent": 0,
                "widthPercent": 100,
                "heightPercent": split_pct,
                "borderRadiusPx": 0,
                "borderColor": "#FFFFFF",
                "borderWidthPx": 0,
            },
            "safeZoneOverlay": False,
        },
        "bRoll": [],
        "overlays": (
            [
                {
                    "id": uid(),
                    "label": "AI Hook",
                    "kind": "hook_banner",
                    "text": hook,
                    "xPercent": 50,
                    "yPercent": 12,
                    "startSec": 0,
                    "endSec": round(min(3.0, b - a), 3),
                    "accentColor": "#FACC15",
                }
            ]
            if settings.get("autoHook")
            else []
        ),
        "audio": {
            "voiceEnhance": True,
            "removeSilence": bool(settings.get("removeSilence")),
            "silenceThresholdSec": 0.6,
            "autoCensorProfanity": bool(settings.get("autoCensorProfanity")),
            "removeFillerWords": False,
            "backgroundMusicTitle": None,
            "musicVolumePercent": 15,
            "voiceVolumePercent": 100,
        },
        "exportQuality": settings["exportQuality"],
        "watermark": False,
        "revision": 1,
        "createdAt": now(),
    }


def _dedupe_titles(clips: list[dict[str, Any]]) -> None:
    seen: set[str] = set()
    for clip in clips:
        base = clip["title"]
        candidate = base
        suffix = 2
        while candidate.lower() in seen:
            candidate = f"{base} ({suffix})"
            suffix += 1
        seen.add(candidate.lower())
        clip["title"] = candidate


def job_for(
    clip: dict[str, Any], owner: str, quality: str, ratio: str, fmt: str
) -> dict[str, Any]:
    snapshot = {
        k: v
        for k, v in clip.items()
        if k not in ("videoUrl", "thumbnailUrl", "downloadUrl", "renderError", "feedback")
    }
    fingerprint = json.dumps(
        [snapshot, quality, ratio, fmt], sort_keys=True, ensure_ascii=False
    ).encode("utf-8")
    jid = hashlib.sha256(fingerprint).hexdigest()
    with gate:
        job = read("export", jid)
        if not job or job["status"] == "failed":
            job = put(
                "export",
                jid,
                {
                    "jobId": jid,
                    "projectId": clip["projectId"],
                    "owner": owner,
                    "status": "queued",
                    "progress": 0,
                    "quality": quality,
                    "aspectRatio": ratio,
                    "format": fmt,
                    "watermark": False,
                    "snapshot": snapshot,
                },
            )
    return job


def export(jid: str) -> None:
    j = read("export", jid)
    if not j:
        return
    if j["status"] == "ready" and j.get("path") and Path(j["path"]).is_file():
        return
    modify("export", jid, lambda r: r.update(status="rendering", progress=10))
    pid = j["projectId"]
    ext = "fcpxml" if j["format"] == "xml" else "mp4"
    out_dir = exports_folder()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{jid}.{ext}"
    clip = j["snapshot"]
    if j["format"] == "xml":
        timeline(source(pid), clip, j["quality"], j["aspectRatio"], out)
        metadata: dict[str, Any] = {}
    else:
        assets = {
            r["id"]: r["path"]
            for r in records("asset") + records("upload")
            if r.get("path")
        }
        metadata = render(source(pid), clip, j["quality"], j["aspectRatio"], out, assets=assets)
    modify(
        "export",
        jid,
        lambda r: r.update(
            status="ready",
            progress=100,
            path=str(out),
            watermark=False,
            downloadUrl=f"{PUBLIC}/api/exports/{jid}/download",
            metadata=metadata,
        ),
    )


def work(kind: str, key: str) -> None:
    try:
        if kind == "project":
            process(key)
        else:
            export(key)
    except Exception as exc:
        if read(kind, key):
            msg = str(exc)[:2200] or type(exc).__name__
            if kind == "project":
                modify(kind, key, lambda row: row.update(status="failed", statusMessage=msg, error=msg))
            else:
                modify(kind, key, lambda row: row.update(status="failed", error=msg))
    finally:
        with gate:
            active.discard((kind, key))


def process(pid: str) -> None:
    project = read("project", pid)
    if not project:
        return
    settings = project["settings"]
    dest = folder(pid)
    dest.mkdir(parents=True, exist_ok=True)

    if not read("source", pid):
        project_stage(pid, "fetching", 5, "Inspecting and loading source media")
        if settings.get("uploadId"):
            upload = read("upload", settings["uploadId"])
            if not upload:
                raise ValueError("Uploaded source media could not be found.")
            src = Path(upload["path"])
            info = {
                "title": upload["filename"],
                "channel": "Local Studio Upload",
                "platform": "upload",
                "sourceOrigin": "local_upload",
            }
        else:
            info = media.probe_url(settings["sourceUrl"])
            info["requestedStartSec"] = float(settings.get("timeframeStartSec") or 0.0)
            info["requestedEndSec"] = float(settings.get("timeframeEndSec") or 0.0)
            project_stage(
                pid,
                "fetching",
                9,
                f"Capturing {info.get('channel') or info.get('platform')} video streams...",
                title=settings.get("title") or info.get("title"),
                channelName=info.get("channel") or "",
                thumbnailUrl=info.get("thumbnailUrl") or "",
                platform=info.get("platform"),
            )
            hb_stop = threading.Event()

            def _heartbeat() -> None:
                pct = 10
                while not hb_stop.wait(6.0):
                    project_stage(
                        pid,
                        "fetching",
                        min(16, pct),
                        f"Capturing {info.get('channel') or info.get('platform')} video streams ({min(16, pct)}%)...",
                    )
                    pct = min(16, pct + 1)

            hb_thread = threading.Thread(target=_heartbeat, daemon=True)
            hb_thread.start()
            try:
                src = media.download(settings["sourceUrl"], dest, info)
            except media.YouTubeVerificationBlockedError:
                oembed_verified = bool(info.get("oembedVerified"))
                if not oembed_verified and str(info.get("platform", "")).startswith("youtube"):
                    oembed = media.fetch_youtube_oembed(settings["sourceUrl"])
                    if oembed:
                        oembed_verified = True
                        info.update(
                            title=str(oembed.get("title") or info.get("title") or "YouTube Video"),
                            channel=str(oembed.get("author_name") or info.get("channel") or "Creator"),
                            thumbnailUrl=str(oembed.get("thumbnail_url") or info.get("thumbnailUrl") or ""),
                            oembedVerified=True,
                        )
                allow_fallback = os.environ.get("CLIPPER_ALLOW_STORYBOARD_FALLBACK", "1") == "1"
                if oembed_verified and allow_fallback:
                    project_stage(
                        pid,
                        "fetching",
                        12,
                        "Verified stream metadata; building interactive 720p storyboard source",
                        title=settings.get("title") or info.get("title"),
                        channelName=info.get("channel"),
                        platform=info.get("platform"),
                        sourceOrigin="storyboard_preview",
                    )
                    src = media.build_storyboard_source(
                        dest,
                        info,
                        prompt=str(settings.get("prompt") or ""),
                        duration_sec=150.0,
                    )
                    info["sourceOrigin"] = "storyboard_preview"
                    info["previewNotice"] = (
                        "YouTube requested account verification from this IP; generated editable & exportable "
                        "storyboard reels from verified stream metadata (attach cookies.txt in Settings or upload raw MP4 "
                        "for original camera frames)."
                    )
                else:
                    raise
            finally:
                hb_stop.set()
                hb_thread.join(timeout=1.0)
        meta = media.inspect(src)
        put("source", pid, {"path": str(src), "info": info, **meta})

    entry = read("source", pid)
    assert entry is not None
    src = Path(entry["path"])
    if entry["info"].get("windowSliced"):
        a = 0.0
        b = float(entry["durationSec"])
    else:
        a = float(settings.get("timeframeStartSec") or 0.0)
        b = min(
            float(entry["durationSec"]),
            float(settings.get("timeframeEndSec") or entry["durationSec"]),
        )
    if a >= b:
        raise ValueError("Selected timeframe lies outside the source duration.")

    project_stage(
        pid,
        "transcribing",
        18,
        "Transcribing speech and analyzing audio/motion peaks",
        durationSec=entry["durationSec"],
        title=settings.get("title") or entry["info"]["title"],
        channelName=entry["info"]["channel"],
        platform=entry["info"]["platform"],
        sourceOrigin=entry["info"].get("sourceOrigin", "local_upload"),
        timeframeEndSec=b,
    )

    if not read("selection", pid):
        activity = read("activity", pid)
        if activity is None:
            motion, energy = analysis.measure(src, a, b, bool(entry["audio"]))
            activity = put("activity", pid, {"motion": motion.tolist(), "energy": energy.tolist()})

        words: list[dict[str, Any]] = []
        cursor = a
        # Checkpointed chunk transcription so long videos/streams resume safely after interruption
        while cursor < b and (max(activity["energy"], default=0) > 0.0001 or entry["audio"]):
            stop = min(b, cursor + 600.0)
            if stop < b and activity["energy"]:
                lo = max(1, int(stop - a) - 20)
                hi = min(len(activity["energy"]), int(stop - a) + 21)
                if hi > lo:
                    stop = a + min(range(lo, hi), key=lambda idx: activity["energy"][idx])
            key = f"{pid}:{round(cursor, 2)}"
            part = read("speech", key)
            if part is None:
                ws, lang = analysis.transcribe(src, cursor, stop, settings.get("language", "auto"), dest)
                part = put("speech", key, {"words": ws, "language": lang, "projectId": pid, "id": key})
            words.extend(part["words"])
            cursor = stop
            if cursor >= b:
                break

        project_stage(pid, "analyzing", 44, "Scoring and ranking unique highlight clips")
        markers = read("project", pid).get("markers", []) if read("project", pid) else []
        picks = analysis.rank(
            words, activity["motion"], activity["energy"], a, b, settings, markers=markers
        )
        clips = [build_clip(pid, i + 1, settings, c) for i, c in enumerate(picks)]
        _dedupe_titles(clips)
        put("selection", pid, {"clips": clips, "words": words})

    selection = read("selection", pid)
    assert selection is not None
    clips = selection["clips"]
    dupes = analysis.find_cross_project_duplicates(pid, clips, records("project"))
    project_stage(
        pid,
        "reframing",
        54,
        f"Selected {len(clips)} unique highlights — rendering previews",
        selectedCount=len(clips),
        duplicateMatches=dupes,
    )

    ready: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for i, c in enumerate(clips):
        project_stage(
            pid,
            "rendering",
            56 + int(42 * i / max(1, len(clips))),
            f"Rendering clip {i + 1} of {len(clips)} (0 watermark)",
        )
        try:
            img = dest / f"{c['id']}.jpg"
            if not img.exists():
                media.command(
                    [
                        media.FFMPEG,
                        "-loglevel",
                        "error",
                        "-ss",
                        c["sourceStartSec"],
                        "-i",
                        src,
                        "-frames:v",
                        1,
                        "-vf",
                        "scale=480:-2",
                        "-y",
                        img,
                    ],
                    timeout=60,
                )
            c["thumbnailUrl"] = f"{PUBLIC}/api/clips/{c['id']}/thumbnail"
            job = job_for(
                c,
                project["owner"],
                c["exportQuality"],
                c["layout"]["aspectRatio"],
                "mp4",
            )
            export(job["jobId"])
            c["downloadUrl"] = f"{PUBLIC}/api/exports/{job['jobId']}/download"
            c["videoUrl"] = f"{PUBLIC}/api/clips/{c['id']}/stream"
            put("clip_stream", c["id"], {"jobId": job["jobId"]})
            ready.append(c)
        except Exception as exc:
            failures.append({"clipId": c["id"], "error": str(exc)[:1000]})
        project_stage(
            pid,
            "rendering",
            56 + int(42 * (i + 1) / max(1, len(clips))),
            f"Rendered {len(ready)} of {len(clips)} clips",
            clips=ready,
            renderedCount=len(ready),
            failures=failures,
        )

    requested = int(settings.get("targetClipCount", 12))
    shortfall = ""
    if len(clips) < requested:
        shortfall = (
            f"Source duration/content yielded {len(clips)} distinct non-overlapping highlights "
            f"(requested {requested}); no duplicate footage was invented."
        )
    if entry["info"].get("previewNotice"):
        notice = str(entry["info"]["previewNotice"])
        shortfall = f"{notice} {shortfall}".strip() if shortfall else notice
    msg = f"{len(ready)} watermark-free clips ready."
    if shortfall:
        msg += f" {shortfall}"
    if failures:
        msg += f" {len(failures)} render(s) failed: {failures[0]['error']}"

    final_status = "failed" if (failures and not ready) else "completed"
    project_stage(
        pid,
        final_status,
        100,
        msg.strip(),
        clips=ready,
        shortfallReason=shortfall,
        thumbnailUrl=ready[0]["thumbnailUrl"] if ready else "",
        renderedCount=len(ready),
        failures=failures,
    )


def rerank_project(pid: str, prompt: str, weights: dict[str, float]) -> list[dict[str, Any]]:
    project = read("project", pid)
    activity = read("activity", pid)
    selection = read("selection", pid)
    if not project or not activity or not selection:
        raise ValueError("Project analysis checkpoints are not available for reranking.")
    settings = {**project["settings"], "prompt": prompt or project["settings"].get("prompt", "")}
    entry = read("source", pid)
    a = float(settings.get("timeframeStartSec") or 0.0)
    b = min(float(entry["durationSec"]), float(settings.get("timeframeEndSec") or entry["durationSec"]))
    markers = project.get("markers", [])
    picks = analysis.rank(
        selection.get("words", []),
        activity["motion"],
        activity["energy"],
        a,
        b,
        settings,
        markers=markers,
        weights=weights,
    )
    clips = [build_clip(pid, i + 1, settings, c) for i, c in enumerate(picks)]
    _dedupe_titles(clips)
    prev_by_span = {
        (round(float(old["sourceStartSec"]), 1), round(float(old["sourceEndSec"]), 1)): old
        for old in project.get("clips", [])
    }
    for c in clips:
        span_key = (round(float(c["sourceStartSec"]), 1), round(float(c["sourceEndSec"]), 1))
        prev = prev_by_span.get(span_key)
        c["thumbnailUrl"] = f"{PUBLIC}/api/clips/{c['id']}/thumbnail"
        c["videoUrl"] = f"{PUBLIC}/api/clips/{c['id']}/stream"
        if prev:
            prev_stream = read("clip_stream", prev["id"])
            if prev_stream and not read("clip_stream", c["id"]):
                put("clip_stream", c["id"], prev_stream)
            if prev.get("downloadUrl"):
                c["downloadUrl"] = prev["downloadUrl"]
    modify("project", pid, lambda row: row.update(clips=clips, prompt=settings["prompt"]))
    return clips
