"""Watermark-free FFmpeg 1080p/2K MP4 + FCPXML rendering with OpenCV face tracking."""
from __future__ import annotations

import math
import re
import tempfile
import wave
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .media import FFMPEG, command, inspect


def number(value: Any, low: float, high: float) -> float:
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("Expected a finite number.")
    return min(high, max(low, n))


def dimensions(ratio: str, quality: str) -> tuple[int, int]:
    unit = 1440 if quality == "2k" else 1080
    return {
        "9:16": (unit, unit * 16 // 9),
        "16:9": (unit * 16 // 9, unit),
        "4:5": (unit, unit * 5 // 4),
        "1:1": (unit, unit),
    }[ratio]


def color(hexcode: str) -> str:
    h = str(hexcode).lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise ValueError("Invalid caption color.")
    return "&H" + h[4:6] + h[2:4] + h[:2] + "&"


def safe_text(text: str) -> str:
    return (
        str(text)
        .replace("\\", "＼")
        .replace("{", "｛")
        .replace("}", "｝")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def clock(t: float) -> str:
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def subtitles(clip: dict[str, Any], w: int, h: int) -> str:
    cfg = clip["captionStyle"]
    words = clip.get("transcript", [])
    font = re.sub(r"[^A-Za-z0-9 _-]", "", cfg.get("fontFamily", "Arial"))[:80] or "Arial"
    size = round(number(cfg.get("fontSizePx", 24), 8, 120) * w / 360)
    content = [
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 2",
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Main,{font},{size},{color(cfg['primaryColor'])[:-1]},&H00FFFFFF,{color(cfg['strokeColor'])[:-1]},&H80000000,-1,0,0,0,100,100,0,0,1,3,1,5,20,20,20,1",
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def line(layer: int, a: float, b: float, txt: str) -> None:
        a_c, b_c = max(0.0, a), min(float(clip["durationSec"]), b)
        if b_c > a_c:
            content.append(f"Dialogue: {layer},{clock(a_c)},{clock(b_c)},Main,,0,0,0,,{txt}")

    layout = clip.get("layout", {})
    pos_y_pct = number(cfg.get("positionYPercent", 74), 5, 95)
    # Respect protected gameplay region if specified so HUD elements are never obscured
    protected = layout.get("protectedRegion")
    if isinstance(protected, dict) and "yPercent" in protected:
        py = number(protected["yPercent"], 0, 100)
        ph = number(protected.get("heightPercent", 20), 1, 100)
        if py <= pos_y_pct <= py + ph:
            pos_y_pct = max(12.0, py - 8.0)

    if cfg.get("presetId", "mozi") != "none":
        y = round(h * pos_y_pct / 100)
        k = int(number(cfg.get("wordsPerLine", 2), 1, 4))
        for pos, word in enumerate(words):
            parts = []
            group_start = (pos // k) * k
            for j, other in enumerate(words[group_start : group_start + k]):
                txt = safe_text(other["text"])
                if cfg.get("uppercase"):
                    txt = txt.upper()
                if cfg.get("autoEmojis") and other.get("emoji"):
                    txt = f"{txt} {safe_text(other['emoji'])}"
                active = j == (pos % k)
                tint = color(cfg["highlightColor"] if active else cfg["primaryColor"])
                pop = (
                    r"\fscx110\fscy110\t(0,120,\fscx100\fscy100)"
                    if active and cfg.get("animation") in ("bounce", "pop")
                    else ""
                )
                parts.append("{\\rMain\\c" + tint + pop + "}" + txt)
            line(
                0,
                float(word["startSec"]),
                float(word["endSec"]),
                f"{{\\pos({w // 2},{y})}}" + " ".join(parts),
            )

    for overlay in clip.get("overlays", []):
        x = round(w * number(overlay.get("xPercent", 50), 0, 100) / 100)
        y = round(h * number(overlay.get("yPercent", 12), 0, 100) / 100)
        line(
            1,
            float(overlay["startSec"]),
            float(overlay["endSec"]),
            f"{{\\pos({x},{y})\\c{color(overlay.get('accentColor', '#FACC15'))}}}"
            + safe_text(overlay["text"]),
        )
    return "\n".join(content) + "\n"


def face_samples(path: Path, start: float, duration: float) -> list[tuple[int, float, float]]:
    import cv2

    detector = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    cap = cv2.VideoCapture(str(path))
    points: list[tuple[int, float, float]] = []
    try:
        for t in range(0, max(1, math.ceil(duration)), 2):
            cap.set(cv2.CAP_PROP_POS_MSEC, (start + t) * 1000)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            fh, fw = frame.shape[:2]
            if not fw or not fh:
                continue
            gray = cv2.cvtColor(
                cv2.resize(frame, (480, max(1, int(480 * fh / fw)))), cv2.COLOR_BGR2GRAY
            )
            boxes = detector.detectMultiScale(gray, 1.1, 4, minSize=(12, 12))
            if len(boxes):
                x, y, bw, bh = max(boxes, key=lambda b: int(b[2]) * int(b[3]))
                cx = (x + bw / 2) / gray.shape[1]
                cy = (y + bh / 2) / gray.shape[0]
                if points:
                    cx = 0.6 * points[-1][1] + 0.4 * cx
                    cy = 0.6 * points[-1][2] + 0.4 * cy
                points.append((t, cx, cy))
    finally:
        cap.release()
    return points


def track_expr(points: list[tuple[int, float, float]], axis: int) -> str:
    expr = f"{points[0][axis]:.4f}"
    for (a, *p), (b, *q) in zip(points, points[1:]):
        if b > a:
            delta = q[axis - 1] - p[axis - 1]
            expr += f"+({delta:.4f})*clip((t-{a})/{b - a},0,1)"
    return expr


def layout_filter(layout: dict[str, Any], w: int, h: int, points: list[tuple[int, float, float]]) -> str:
    fit = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    mode = layout.get("mode", "auto_reframe")
    if mode == "fit" or (mode == "auto_reframe" and not points):
        return "[0:v:0]" + fit
    cx = track_expr(points, 1) if points else ".5"
    cy = track_expr(points, 2) if points else ".5"
    crop = f"x='clip(iw*({cx})-ow/2,0,iw-ow)':y='clip(ih*({cy})-oh/2,0,ih-oh)'"
    if mode in ("dual_screen", "reaction_split"):
        top = max(2, 2 * round(h * number(layout.get("splitRatioPercent", 38), 25, 55) / 200))
        bot = max(2, h - top)
        box = layout.get("camBox") or {}
        bw = number(box.get("widthPercent", 100), 10, 100) / 100
        bh = number(box.get("heightPercent", 40), 10, 100) / 100
        left = number(box.get("xPercent", 0), 0, 100) / 100
        up = number(box.get("yPercent", 0), 0, 100) / 100
        if points:
            cam = f"crop=max(2\\,trunc(iw*{bw}/2)*2):max(2\\,trunc(ih*{bh}/2)*2):{crop}"
        else:
            cam = f"crop=max(2\\,trunc(iw*{bw}/2)*2):max(2\\,trunc(ih*{bh}/2)*2):iw*{min(left, 1 - bw)}:ih*{min(up, 1 - bh)}"
        return (
            f"[0:v:0]split=2[cam][game];"
            f"[cam]{cam},scale={w}:{top}:force_original_aspect_ratio=increase,crop={w}:{top},setsar=1[c];"
            f"[game]scale={w}:{bot}:force_original_aspect_ratio=decrease,pad={w}:{bot}:(ow-iw)/2:(oh-ih)/2,setsar=1[g];"
            f"[c][g]vstack"
        )
    return f"[0:v:0]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:{crop}"


def cuts_for(clip: dict[str, Any]) -> list[tuple[float, float]]:
    words = clip.get("transcript", [])
    audio = clip.get("audio", {})
    dur = float(clip["durationSec"])
    cuts: list[tuple[float, float]] = []
    for i, word in enumerate(words):
        if audio.get("removeFillerWords") and re.fullmatch(r"(?i)(um+|uh+|erm)[,.!?]?", word["text"]):
            cuts.append((float(word["startSec"]), float(word["endSec"])))
        if i and audio.get("removeSilence"):
            a = float(words[i - 1]["endSec"]) + 0.12
            b = float(word["startSec"]) - 0.12
            if b - a >= number(audio.get("silenceThresholdSec", 0.6), 0.1, 10):
                cuts.append((a, b))
    # Never cut so much that output shrinks under 0.5s
    removed = sum(max(0.0, b - a) for a, b in cuts)
    if dur - removed < 0.5:
        return []
    return cuts


def _write_silence_wav(path: Path, sample_rate: int = 48000, seconds: float = 1.0) -> None:
    frames = int(sample_rate * seconds)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00" * (frames * 4))


def render(
    source: Path,
    clip: dict[str, Any],
    quality: str,
    ratio: str,
    output: Path,
    *,
    raw_preview: bool = False,
    assets: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Render a zero-watermark H.264/AAC MP4 clip with exact output geometry."""
    w, h = dimensions(ratio, quality)
    source = Path(source).resolve()
    meta = inspect(source)
    start = float(clip["sourceStartSec"])
    dur = max(0.5, float(clip["durationSec"]))
    layout = clip["layout"]

    points: list[tuple[int, float, float]] = []
    if not raw_preview and layout.get("faceTracking") and layout.get("mode") in (
        "auto_reframe",
        "dual_screen",
        "reaction_split",
    ):
        points = face_samples(source, start, dur)

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp)
        graph = layout_filter(layout, w, h, points) + ",setsar=1,fps=30"
        args: list[Any] = [
            FFMPEG,
            "-nostdin",
            "-y",
            "-loglevel",
            "error",
            "-ss",
            start,
            "-t",
            dur,
            "-i",
            source,
        ]
        audio_index = 0
        if not meta["audio"]:
            # Generate WAV silence cleanly (imageio-ffmpeg Windows build omits lavfi/anullsrc)
            silence_wav = folder / "silence.wav"
            _write_silence_wav(silence_wav)
            args.extend(["-stream_loop", "-1", "-t", dur, "-i", silence_wav])
            audio_index = 1

        aud = f"[{audio_index}:a:0]aresample=48000"
        if not raw_preview:
            for i, br in enumerate(clip.get("bRoll", [])):
                asset_path = (assets or {}).get(br.get("assetId") or "")
                if not asset_path or not Path(asset_path).is_file():
                    continue
                n = audio_index + 1 + i
                args.extend(["-stream_loop", "-1", "-t", dur, "-i", asset_path])
                full = br.get("style") == "full"
                ow, oh = (w, h) if full else (w // 2 // 2 * 2, h // 3 // 2 * 2)
                a = number(br.get("startSec", 0), 0, dur)
                b = number(br.get("endSec", dur), 0, dur)
                graph += (
                    f"[base{i}];[{n}:v]scale={ow}:{oh}:force_original_aspect_ratio=increase,"
                    f"crop={ow}:{oh}[br{i}];[base{i}][br{i}]overlay=(W-w)/2:0:enable='between(t,{a},{b})'"
                )
            if clip.get("transcript") or clip.get("overlays"):
                (folder / "captions.ass").write_text(subtitles(clip, w, h), encoding="utf-8-sig")
                graph += ",ass=captions.ass"
            config = clip.get("audio", {})
            aud += f",volume={number(config.get('voiceVolumePercent', 100), 0, 200) / 100}"
            if config.get("voiceEnhance"):
                aud += ",highpass=f=70,acompressor"
            if config.get("autoCensorProfanity"):
                for word in clip.get("transcript", []):
                    if re.search(r"\b(fuck\w*|shit\w*|bitch)\b", word["text"], re.I):
                        aud += f",volume=0:enable='between(t,{float(word['startSec'])},{float(word['endSec'])})'"
            cuts = cuts_for(clip)
            if cuts:
                expr = "+".join(f"between(t,{a:.4f},{b:.4f})" for a, b in cuts)
                graph += f",select='not({expr})',setpts=N/(30*TB)"
                aud += f",asetnsamples=n=480,aselect='not({expr})',asetpts=N/SR/TB"

        filter_graph = graph + "[v];" + aud + "[a]"
        (folder / "filters.txt").write_text(filter_graph, encoding="utf-8")
        tmp = folder / "output.mp4"
        command(
            [
                *args,
                "-filter_complex_threads",
                2,
                "-filter_complex",
                filter_graph,
                "-map",
                "[v]",
                "-map",
                "[a]",
                "-t",
                dur,
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                19,
                "-threads",
                4,
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                tmp,
            ],
            cwd=folder,
            timeout=300,
        )
        actual = inspect(tmp)
        if (actual["width"], actual["height"]) != (w, h):
            raise ValueError("Export dimensions did not match requested format.")
        tmp.replace(output)
        return actual


def timeline(source: Path, clip: dict[str, Any], quality: str, ratio: str, path: Path) -> None:
    """Export Premiere/FCP-compatible FCPXML v1.9 timeline with zero watermark."""
    meta = inspect(source)
    w, h = dimensions(ratio, quality)
    path.parent.mkdir(parents=True, exist_ok=True)
    root = ET.Element("fcpxml", version="1.9")
    res = ET.SubElement(root, "resources")
    for name, width, height in [("r1", w, h), ("r2", meta["width"], meta["height"])]:
        ET.SubElement(
            res, "format", id=name, frameDuration="1/30s", width=str(width), height=str(height)
        )
    sec = lambda t: f"{round(float(t) * 30)}/30s"
    asset = ET.SubElement(
        res,
        "asset",
        id="r3",
        name=source.name,
        start="0s",
        duration=sec(meta["durationSec"]),
        hasVideo="1",
        hasAudio=str(int(bool(meta["audio"]))),
        format="r2",
    )
    ET.SubElement(asset, "media-rep", kind="original-media", src=source.resolve().as_uri())
    event = ET.SubElement(ET.SubElement(root, "library"), "event", name="ClipperMotion")
    seq = ET.SubElement(
        ET.SubElement(event, "project", name=clip["title"]),
        "sequence",
        format="r1",
        duration=sec(clip["durationSec"]),
    )
    ET.SubElement(
        ET.SubElement(seq, "spine"),
        "asset-clip",
        ref="r3",
        name=clip["title"],
        offset="0s",
        start=sec(clip["sourceStartSec"]),
        duration=sec(clip["durationSec"]),
    )
    path.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))
