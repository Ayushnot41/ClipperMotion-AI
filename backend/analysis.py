"""Measure speech, loudness and screen changes on the original source timeline."""
import math
import os
import re
import subprocess
from functools import lru_cache

import numpy as np

from .media import FFMPEG


def measure(path, start, end, audio):
    count = math.ceil(end - start)
    motion, energy = np.zeros(count), np.zeros(count)
    streams = [(["-vf", "fps=2,scale=32:18", "-pix_fmt", "gray", "-f", "rawvideo"], 576, False)]
    if audio:
        streams.append((["-vn", "-ac", "1", "-ar", "8000", "-f", "s16le"], 16000, True))
    for args, size, sound in streams:
        cmd = [FFMPEG, "-nostdin", "-loglevel", "error", "-ss", str(start), "-i", str(path),
               "-t", str(end-start), *args, "pipe:1"]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
            previous = None
            for index in range(count if sound else 2*count):
                data = p.stdout.read(size)
                if not data:
                    break
                values = np.frombuffer(data, dtype="<i2" if sound else "u1").astype(float)
                if sound:
                    energy[index] = np.sqrt(np.mean(values**2)) / 32768
                elif previous is not None and len(values) == len(previous):
                    motion[index//2] += np.mean(abs(values-previous)) / 255
                previous = values
            p.stdout.read()
            if p.wait():
                raise ValueError("Could not analyze the source streams.")
    return motion, energy


@lru_cache(maxsize=1)
def speech_model():
    from faster_whisper import WhisperModel
    return WhisperModel(os.getenv("CLIPPER_MODEL", "base"), device=os.getenv("CLIPPER_DEVICE", "cpu"),
                        compute_type=os.getenv("CLIPPER_COMPUTE", "int8"))


def transcribe(path, start, end, language, scratch):
    from .media import command
    wav = scratch / "speech.wav"
    command([FFMPEG, "-y", "-loglevel", "error", "-ss", start, "-i", path, "-t", end-start,
             "-vn", "-ac", 1, "-ar", 16000, wav])
    languages = {"english": "en", "hindi": "hi", "bengali": "bn", "spanish": "es",
                 "french": "fr", "german": "de", "japanese": "ja", "portuguese": "pt"}
    code = languages.get(language.lower(), language.lower() if len(language) == 2 else None)
    try:
        segments, info = speech_model().transcribe(str(wav), word_timestamps=True, vad_filter=True, language=code)
        words = []
        for segment in segments:
            for w in segment.words or []:
                if w.word.strip() and w.end > w.start:
                    words.append(dict(id=f"w{len(words)}", text=w.word.strip(),
                                      startSec=start + w.start, endSec=min(end, start + w.end)))
        return words, info.language
    finally:
        wav.unlink(missing_ok=True)


def sentences(words):
    groups, group = [], []
    for i, word in enumerate(words):
        group.append(word)
        next_word = words[i+1] if i+1 < len(words) else None
        if (not next_word or re.search(r"[.!?।。！？][\"'”]?$", word["text"])
                or next_word["startSec"] - word["endSec"] > .85):
            groups.append(group)
            group = []
    return groups


def rank(words, motion, energy, start, end, settings):
    target = {"under_30": 23, "30_60": 42, "60_90": 72, "90_180": 115}.get(settings["clipLength"], 32)
    motion = np.asarray(motion)
    energy = np.asarray(energy)
    def normalized(signal):
        return np.minimum(1, signal / max(.015, np.percentile(signal, 95)))
    activity = .55 * normalized(motion) + .45 * normalized(energy)
    groups = sentences(words)
    windows = []
    for i, group in enumerate(groups):
        a, b = group[0]["startSec"], group[-1]["endSec"]
        for subsequent in groups[i+1:]:
            following = subsequent[-1]["endSec"]
            if b-a >= target*.67 or following-a > target*1.35 or subsequent[0]["startSec"]-b > 3:
                break
            b = following
        windows.append((a, b))
    # Include action without dialogue. Never place either boundary inside speech.
    for i in sorted(range(len(activity)), key=lambda n: -activity[n]):
        if motion[i] < .016 or (i and activity[i] < activity[i-1]) or (i+1<len(activity) and activity[i]<activity[i+1]):
            continue
        a = max(start, min(start+i-target*.36, end-target))
        b = min(end, a+target)
        if not any(g[0]["startSec"] < b and g[-1]["endSec"] > a for g in groups):
            windows.append((a,b))
    terms = set(re.findall(r"\w+", settings.get("prompt","").lower()))
    candidates = []
    for a,b in windows:
        if b-a < min(2, end-start) or b <= a:
            continue
        spoken = [w for w in words if w["startSec"] >= a-.001 and w["endSec"] <= b+.001]
        vocab = set(re.findall(r"\w+", " ".join(w["text"] for w in spoken).lower()))
        chunk = activity[max(0,int(a-start)):max(1,math.ceil(b-start))]
        if not len(chunk):
            continue
        hook = float(np.mean(chunk[:3])) + .3 * bool(vocab & {"wait","why","how","watch","look","what","clutch"})
        score = .35*min(1,hook) + .25*float(max(chunk)) + .2*float(np.mean(chunk)) + .12*bool(spoken) + .08*min(1,len(terms & vocab))
        candidates.append((score,a,b,spoken,vocab))
    selected = []
    for item in sorted(candidates, key=lambda x:-x[0]):
        _,a,b,_,v = item
        if any(max(a,x[1]) < min(b,x[2]) or (v and len(v & x[4])/max(1,len(v | x[4])) > .8) for x in selected):
            continue
        selected.append(item)
        if len(selected) == settings["targetClipCount"]:
            break
    return selected

