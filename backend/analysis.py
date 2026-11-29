"""Speech transcription, signal measurement, highlight ranking & moment search."""
from __future__ import annotations

import math
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from .media import FFMPEG, command
from .storage import cache_root

HOOK_WORDS = {
    "wait",
    "why",
    "how",
    "watch",
    "look",
    "what",
    "clutch",
    "insane",
    "secret",
    "stop",
    "never",
    "always",
    "huge",
    "crazy",
    "mistake",
    "finally",
}


def measure(path: Path, start: float, end: float, has_audio: bool) -> tuple[np.ndarray, np.ndarray]:
    """Measure per-second pixel motion and RMS audio energy across [start, end]."""
    count = max(1, math.ceil(end - start))
    motion = np.zeros(count, dtype=float)
    energy = np.zeros(count, dtype=float)
    streams: list[tuple[list[str], int, bool]] = [
        (["-vf", "fps=2,scale=32:18", "-pix_fmt", "gray", "-f", "rawvideo"], 576, False)
    ]
    if has_audio:
        streams.append((["-vn", "-ac", "1", "-ar", "8000", "-f", "s16le"], 16000, True))
    dur = max(0.1, end - start)
    for args, size, sound in streams:
        cmd = [
            FFMPEG,
            "-nostdin",
            "-loglevel",
            "error",
            "-ss",
            str(start),
            "-i",
            str(path),
            "-t",
            str(dur),
            *args,
            "pipe:1",
        ]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            assert proc.stdout is not None
            previous = None
            limit = count if sound else 2 * count
            for index in range(limit):
                data = proc.stdout.read(size)
                if not data:
                    break
                values = np.frombuffer(data, dtype="<i2" if sound else "u1").astype(float)
                if not len(values):
                    continue
                if sound:
                    energy[min(count - 1, index)] = float(np.sqrt(np.mean(values**2)) / 32768.0)
                elif previous is not None and len(values) == len(previous):
                    motion[min(count - 1, index // 2)] += float(np.mean(np.abs(values - previous)) / 255.0)
                previous = values
            proc.stdout.read()
            if proc.wait():
                raise ValueError("Could not analyze the source media streams.")
    return motion, energy


@lru_cache(maxsize=1)
def speech_model():
    from faster_whisper import WhisperModel

    hf_cache = Path(os.environ.get("HF_HOME") or (cache_root() / "hf")).resolve()
    hf_cache.mkdir(parents=True, exist_ok=True)
    return WhisperModel(
        os.getenv("CLIPPER_MODEL", "tiny.en"),
        device=os.getenv("CLIPPER_DEVICE", "cpu"),
        compute_type=os.getenv("CLIPPER_COMPUTE", "int8"),
        download_root=str(hf_cache),
    )


def transcribe(
    path: Path, start: float, end: float, language: str, scratch: Path
) -> tuple[list[dict[str, Any]], str]:
    """Run local faster-whisper word-level transcription with offline-safe fallback."""
    if os.environ.get("CLIPPER_TRANSCRIBE", "1") == "0":
        return [], language or "auto"
    wav = scratch / "speech.wav"
    dur = max(0.1, end - start)
    try:
        command(
            [
                FFMPEG,
                "-y",
                "-loglevel",
                "error",
                "-ss",
                start,
                "-i",
                path,
                "-t",
                dur,
                "-vn",
                "-ac",
                1,
                "-ar",
                16000,
                wav,
            ],
            timeout=120,
        )
    except Exception:
        return [], language or "auto"

    languages = {
        "english": "en",
        "hindi": "hi",
        "bengali": "bn",
        "spanish": "es",
        "french": "fr",
        "german": "de",
        "japanese": "ja",
        "portuguese": "pt",
    }
    code = languages.get(language.lower(), language.lower() if len(language) == 2 else None)
    try:
        segments, info = speech_model().transcribe(
            str(wav), word_timestamps=True, vad_filter=True, language=code
        )
        words: list[dict[str, Any]] = []
        for segment in segments:
            for w in segment.words or []:
                text = (w.word or "").strip()
                if text and w.end > w.start:
                    words.append(
                        {
                            "id": f"w{len(words)}",
                            "text": text,
                            "startSec": round(start + float(w.start), 3),
                            "endSec": round(min(end, start + float(w.end)), 3),
                        }
                    )
        return words, str(getattr(info, "language", None) or code or "en")
    except Exception:
        # Never fabricate spoken words when transcription model is unavailable offline.
        return [], language or "auto"
    finally:
        wav.unlink(missing_ok=True)


def sentences(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    group: list[dict[str, Any]] = []
    for i, word in enumerate(words):
        group.append(word)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if (
            not nxt
            or re.search(r"[.!?।。！？][\"'”]?$", word["text"])
            or float(nxt["startSec"]) - float(word["endSec"]) > 0.85
        ):
            groups.append(group)
            group = []
    return groups


def _preset_duration(clip_length: str, total_span: float, requested: int) -> float:
    base = {"under_30": 22.0, "30_60": 42.0, "60_90": 72.0, "90_180": 115.0}.get(
        clip_length, 32.0
    )
    if total_span >= base * requested * 0.65:
        return base
    # Scale window down sensibly for medium sources, leaving genuine shortfall on tiny sources (<15s)
    return max(3.0, min(base, total_span / max(1, min(requested, int(total_span // 3)))))


def rank(
    words: list[dict[str, Any]],
    motion: list[float] | np.ndarray,
    energy: list[float] | np.ndarray,
    start: float,
    end: float,
    settings: dict[str, Any],
    markers: list[dict[str, Any]] | None = None,
    weights: dict[str, float] | None = None,
) -> list[tuple[float, float, float, list[dict[str, Any]], set[str], dict[str, Any]]]:
    """Rank disjoint viral highlight windows with measured signal breakdowns."""
    span = max(0.5, float(end) - float(start))
    target_count = min(15, max(10, int(settings.get("targetClipCount") or 12)))
    target = _preset_duration(settings.get("clipLength", "auto"), span, target_count)

    m_arr = np.asarray(motion, dtype=float)
    e_arr = np.asarray(energy, dtype=float)
    if not len(m_arr):
        m_arr = np.ones(max(1, math.ceil(span)), dtype=float) * 0.1
    if not len(e_arr):
        e_arr = np.zeros_like(m_arr)

    m_norm = np.minimum(1.0, m_arr / max(0.015, float(np.percentile(m_arr, 95))))
    e_norm = np.minimum(1.0, e_arr / max(0.015, float(np.percentile(e_arr, 95))))
    has_audio_signal = bool(float(np.max(e_arr)) > 0.001)
    activity = (0.52 * m_norm + 0.48 * e_norm) if has_audio_signal else m_norm

    marker_times = [float(mk["timestampSec"]) for mk in (markers or []) if start <= float(mk.get("timestampSec", -1)) <= end]
    groups = sentences(words)
    windows: list[tuple[float, float]] = []

    # 1. Creator markers become priority candidate anchors
    for mt in marker_times:
        a = max(start, min(mt - target * 0.3, end - target))
        b = min(end, a + target)
        if b - a >= min(1.5, span):
            windows.append((a, b))

    # 2. Sentence-boundary speech windows
    for i, group in enumerate(groups):
        a, b = float(group[0]["startSec"]), float(group[-1]["endSec"])
        for subsequent in groups[i + 1 :]:
            following = float(subsequent[-1]["endSec"])
            if (
                b - a >= target * 0.67
                or following - a > target * 1.35
                or float(subsequent[0]["startSec"]) - b > 3.0
            ):
                break
            b = following
        windows.append((a, b))

    # 3. Motion + energy peak windows across timeline
    for i in sorted(range(len(activity)), key=lambda idx: -float(activity[idx])):
        a = max(start, min(start + i - target * 0.35, end - target))
        b = min(end, a + target)
        if b - a < min(1.5, span):
            continue
        if not any(float(g[0]["startSec"]) < b and float(g[-1]["endSec"]) > a for g in groups):
            windows.append((a, b))

    # 4. Uniform temporal sweeps so long streams/videos reliably yield 10-15 distinct windows
    if span >= 30.0:
        max_slices = min(target_count * 2, max(1, int(span // max(3.0, min(target, 10.0)))))
        step = span / max_slices
        w_len = min(target, max(3.0, step * 0.92))
        for k in range(max_slices):
            a = start + k * step
            b = min(end, a + w_len)
            if b - a >= 2.0:
                windows.append((a, b))
    elif not windows:
        windows.append((start, end))

    w_cfg = weights or {}
    w_speech = float(w_cfg.get("speechWeight", 0.35))
    w_audio = float(w_cfg.get("audioWeight", 0.25))
    w_motion = float(w_cfg.get("motionWeight", 0.25))
    w_kw = float(w_cfg.get("keywordWeight", 0.15))
    terms = set(re.findall(r"\w+", str(settings.get("prompt", "")).lower()))

    candidates = []
    for a, b in windows:
        if b <= a or (b - a < min(1.5, span)):
            continue
        spoken = [w for w in words if float(w["startSec"]) >= a - 0.05 and float(w["endSec"]) <= b + 0.05]
        vocab = set(re.findall(r"\w+", " ".join(w["text"] for w in spoken).lower()))
        i0 = max(0, min(len(activity) - 1, int(a - start)))
        i1 = max(i0 + 1, min(len(activity), math.ceil(b - start)))
        m_slice = m_norm[i0:i1]
        e_slice = e_norm[i0:i1]
        a_slice = activity[i0:i1]

        peak_m = float(np.max(m_slice))
        mean_m = float(np.mean(m_slice))
        peak_e = float(np.max(e_slice))
        hook_energy = float(np.mean(a_slice[: min(3, len(a_slice))]))
        hook_boost = 0.28 if (vocab & HOOK_WORDS) else 0.0
        marker_boost = 0.2 if any(a - 1.0 <= mt <= b + 1.0 for mt in marker_times) else 0.0
        kw_score = min(1.0, len(terms & vocab) / max(1, len(terms))) if terms else 0.0
        speech_score = 1.0 if len(spoken) >= 3 else (0.5 if spoken else 0.0)

        raw_score = (
            w_speech * (0.6 * speech_score + 0.4 * min(1.0, hook_energy + hook_boost))
            + w_audio * peak_e
            + w_motion * (0.65 * peak_m + 0.35 * mean_m)
            + w_kw * kw_score
            + marker_boost
        )
        norm_score = min(0.99, max(0.55, 0.55 + 0.44 * min(1.0, raw_score)))
        breakdown = {
            "overall": round(99 * norm_score),
            "hook": min(99, round(99 * min(1.0, 0.6 + 0.4 * (hook_energy + hook_boost + marker_boost)))),
            "flow": min(99, round(99 * (0.88 if len(spoken) >= 3 else 0.68))),
            "engagement": min(99, round(99 * min(1.0, 0.58 + 0.42 * max(peak_e, peak_m)))),
            "trendFit": min(99, round(99 * (0.72 + 0.25 * max(kw_score, marker_boost)))),
            "signals": {
                "motionPeak": round(peak_m, 3),
                "audioPeak": round(peak_e, 3),
                "wordCount": len(spoken),
                "keywordHits": sorted(terms & vocab),
                "markerBoosted": marker_boost > 0,
            },
        }
        candidates.append((norm_score, round(a, 3), round(b, 3), spoken, vocab, breakdown))

    selected = []
    for item in sorted(candidates, key=lambda x: -x[0]):
        _, a, b, _, v, _ = item
        # Strictly disjoint timestamps + low lexical duplication
        overlaps = any(max(a, x[1]) < min(b, x[2]) - 0.01 for x in selected)
        lexical_dup = any(
            v and x[4] and (len(v & x[4]) / max(1, len(v | x[4])) > 0.78)
            for x in selected
        )
        if overlaps or lexical_dup:
            continue
        selected.append(item)
        if len(selected) == target_count:
            break

    # Fill open contiguous gaps on eligible sources (>=45s) so 10-15 disjoint highlights are delivered reliably
    min_gap = 4.0 if span >= 45.0 else 9999.0
    while len(selected) < target_count:
        ordered = sorted(selected, key=lambda x: x[1])
        gaps: list[tuple[float, float]] = []
        cur = float(start)
        for item in ordered:
            if item[1] - cur >= min_gap:
                gaps.append((cur, float(item[1])))
            cur = max(cur, float(item[2]))
        if float(end) - cur >= min_gap:
            gaps.append((cur, float(end)))
        if not gaps:
            break
        ga, gb = max(gaps, key=lambda g: g[1] - g[0])
        seg_dur = min(target, gb - ga)
        if seg_dur < min_gap:
            break
        sa = round(ga, 3)
        sb = round(ga + seg_dur, 3)
        spoken = [w for w in words if float(w["startSec"]) >= sa - 0.05 and float(w["endSec"]) <= sb + 0.05]
        vocab = set(re.findall(r"\w+", " ".join(w["text"] for w in spoken).lower()))
        i0 = max(0, min(len(activity) - 1, int(sa - start)))
        i1 = max(i0 + 1, min(len(activity), math.ceil(sb - start)))
        peak_m = float(np.max(m_norm[i0:i1]))
        peak_e = float(np.max(e_norm[i0:i1]))
        norm_score = min(0.95, max(0.58, 0.62 + 0.3 * max(peak_m, peak_e)))
        breakdown = {
            "overall": round(99 * norm_score),
            "hook": min(99, round(99 * (0.65 + 0.3 * peak_m))),
            "flow": min(99, round(99 * (0.85 if len(spoken) >= 3 else 0.72))),
            "engagement": min(99, round(99 * (0.64 + 0.32 * max(peak_m, peak_e)))),
            "trendFit": 76,
            "signals": {
                "motionPeak": round(peak_m, 3),
                "audioPeak": round(peak_e, 3),
                "wordCount": len(spoken),
                "keywordHits": [],
                "markerBoosted": False,
            },
        }
        selected.append((norm_score, sa, sb, spoken, vocab, breakdown))

    selected.sort(key=lambda x: x[1])
    return selected


def search_moments(clips: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    terms = set(re.findall(r"\w+", query.lower()))
    if not terms:
        return []
    exact_matches = []
    partial_matches = []
    for clip in clips:
        text = " ".join(
            [clip.get("title", ""), clip.get("hookText", ""), *(w.get("text", "") for w in clip.get("transcript", []))]
        ).lower()
        hits = [
            t
            for t in terms
            if re.search(rf"\b{re.escape(t)}\b", text) or (len(t) > 2 and t in text)
        ]
        if not hits:
            continue
        item = {
            "clipId": clip["id"],
            "title": clip["title"],
            "sourceStartSec": clip["sourceStartSec"],
            "sourceEndSec": clip["sourceEndSec"],
            "matchedTerms": hits,
            "score": len(hits),
        }
        if len(hits) == len(terms):
            exact_matches.append(item)
        else:
            partial_matches.append(item)
    matches = exact_matches if exact_matches else partial_matches
    return sorted(matches, key=lambda m: -m["score"])


def find_cross_project_duplicates(
    project_id: str, new_clips: list[dict[str, Any]], existing_projects: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Detect duplicate spoken hooks/transcripts across previously saved projects."""
    known: list[tuple[str, str, set[str]]] = []
    for p in existing_projects:
        if p.get("id") == project_id:
            continue
        for c in p.get("clips", []):
            vocab = set(
                re.findall(
                    r"\w+",
                    f"{c.get('title', '')} {' '.join(w.get('text', '') for w in c.get('transcript', []))}".lower(),
                )
            )
            if len(vocab) >= 4:
                known.append((p["id"], c["id"], vocab))
    matches = []
    for c in new_clips:
        c_vocab = set(
            re.findall(
                r"\w+",
                f"{c.get('title', '')} {' '.join(w.get('text', '') for w in c.get('transcript', []))}".lower(),
            )
        )
        if len(c_vocab) < 4:
            continue
        for other_pid, other_cid, k_vocab in known:
            sim = len(c_vocab & k_vocab) / max(1, len(c_vocab | k_vocab))
            if sim >= 0.72:
                matches.append(
                    {
                        "clipId": c["id"],
                        "matchedProjectId": other_pid,
                        "matchedClipId": other_cid,
                        "similarity": round(sim, 3),
                    }
                )
                break
    return matches
