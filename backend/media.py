"""Source analysis and media rendering. All subprocesses use argument arrays."""
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import numpy as np

from .storage import uid

FFMPEG = os.getenv("FFMPEG_BINARY", "ffmpeg")
FFPROBE = os.getenv("FFPROBE_BINARY", "ffprobe")
FORMATS = "mov,matroska,webm,mov,mp4,m4a,3gp,3g2,mj2"
RATIOS = {"9:16": (9, 16), "1:1": (1, 1), "4:5": (4, 5), "16:9": (16, 9)}
HOSTS = {"youtube.com": "youtube", "youtu.be": "youtube", "twitch.tv": "twitch", "kick.com": "kick",
         "vimeo.com": "vimeo", "rumble.com": "rumble", "drive.google.com": "drive", "zoom.us": "zoom",
         "loom.com": "loom", "riverside.fm": "riverside", "streamyard.com": "streamyard",
         "facebook.com": "facebook", "linkedin.com": "linkedin", "x.com": "twitter", "twitter.com": "twitter",
         "instagram.com": "instagram", "tiktok.com": "tiktok"}
SOURCE_LIMIT = int(os.getenv("CLIPPER_MAX_SECONDS", "21600"))


def command(args, timeout=300, cwd=None):
    cp = subprocess.run([str(arg) for arg in args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        timeout=timeout, cwd=cwd, stdin=subprocess.DEVNULL)
    if cp.returncode:
        detail = cp.stderr.decode(errors="replace").strip().splitlines()
        raise ValueError(detail[-1][:300] if detail else "Media command failed.")
    return cp.stdout


def source_args(path):
    return ["-protocol_whitelist", "file", "-format_whitelist", FORMATS, "-i", str(path)]


def inspect(path):
    info = json.loads(command([FFPROBE, "-v", "error", "-show_format", "-show_streams",
                               "-of", "json", *source_args(path)], 45))
    stream = next((s for s in info["streams"] if s["codec_type"] == "video" and
                   not s.get("disposition", {}).get("attached_pic")), None)
    duration = float(info["format"].get("duration", 0))
    if not stream or not math.isfinite(duration) or not 0 < duration <= SOURCE_LIMIT:
        raise ValueError("A video with a finite duration inside the configured limit is required.")
    return {"duration": duration, "width": stream["width"], "height": stream["height"],
            "audio": any(s["codec_type"] == "audio" for s in info["streams"])}


def platform(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.username or parts.password or parts.port not in (443, None):
        raise ValueError("Use an HTTPS link from a supported video platform.")
    host = parts.hostname or ""
    for domain, name in HOSTS.items():
        if host == domain or host.endswith("." + domain):
            return name
    raise ValueError("Unsupported video host.")


def downloader(url):
    platform(url)
    return [sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist", "--socket-timeout", "15",
            "--retries", "2", "--extractor-retries", "1", "--no-warnings"]


def probe_url(url):
    info = json.loads(command([*downloader(url), "--skip-download", "--dump-single-json", "--", url], 60))
    live = bool(info.get("is_live"))
    height = max([int(f.get("height") or 0) for f in info.get("formats", [])] or [0])
    return {"platform": "youtube_live" if live and platform(url) == "youtube" else platform(url),
            "title": info.get("title") or "Video", "channel": info.get("uploader") or "",
            "durationSec": info.get("duration") or 0, "isLiveOrVod": live or bool(info.get("was_live")),
            "thumbnailUrl": info.get("thumbnail") or "", "isLive": live,
            "maxResolution": "4k" if height >= 2160 else "2k" if height >= 1440 else "1080p"}


def download(url, folder, meta):
    args = downloader(url)
    if meta["isLive"]:
        limit = max(15, min(SOURCE_LIMIT, int(os.getenv("CLIPPER_LIVE_SECONDS", "900"))))
        args += ["--download-sections", f"*0-{limit}"]
    elif meta["durationSec"] > SOURCE_LIMIT:
        raise ValueError("Source exceeds the configured duration limit.")
    if Path(FFMPEG).is_file():
        args += ["--ffmpeg-location", str(Path(FFMPEG).parent)]
    command([*args, "-f", "bv*+ba/b", "--merge-output-format", "mkv", "--remux-video", "mkv",
             "--max-filesize", "8G", "-o", str(folder / "source.%(ext)s"), "--", url], SOURCE_LIMIT + 300)
    path = folder / "source.mkv"
    if not path.exists():
        raise ValueError("No playable video was downloaded.")
    return path


@lru_cache(maxsize=1)
def speech_model():
    from faster_whisper import WhisperModel
    return WhisperModel(os.getenv("CLIPPER_WHISPER_MODEL", "base"), device="cpu", compute_type="int8")


def transcribe(path, language, start, end, has_audio):
    if not has_audio or os.getenv("CLIPPER_TRANSCRIBE", "1") == "0":
        return []
    with tempfile.TemporaryDirectory() as temp_dir:
        wave = Path(temp_dir) / "speech.wav"
        command([FFMPEG, "-v", "error", "-ss", start, *source_args(path), "-t", end-start,
                 "-vn", "-ar", "16000", "-ac", "1", wave], SOURCE_LIMIT)
        lang = {"english":"en", "hindi":"hi", "bengali":"bn", "spanish":"es"}.get(language.lower(), language.lower())
        segments, _ = speech_model().transcribe(str(wave), language=lang if len(lang)==2 else None,
                                                 word_timestamps=True, vad_filter=True)
        return [{"text": w.word.strip(), "startSec": round(w.start+start,3), "endSec": round(w.end+start,3)}
                for s in segments for w in s.words or [] if w.word.strip() and w.end > w.start]


def signals(path, start, end, audio):
    count = max(1, math.ceil(end-start))
    args = [FFMPEG, "-v", "error", "-ss", start, *source_args(path), "-t", end-start]
    frames = np.frombuffer(command([*args, "-vf", "fps=1,scale=32:18,format=gray", "-an",
                                    "-f", "rawvideo", "-"], SOURCE_LIMIT), dtype=np.uint8).reshape(-1,576)
    motion = np.zeros(count)
    if len(frames)>1:
        changes = np.abs(np.diff(frames.astype(np.int16), axis=0)).mean(axis=1)
        motion[1:min(count,len(frames))] = changes[:count-1]
    levels = np.zeros(count)
    if audio:
        pcm = np.frombuffer(command([*args,"-vn","-ac","1","-ar","400","-f","s16le","-"], SOURCE_LIMIT),
                            dtype="<i2").astype(float)
        samples = np.zeros(count*400)
        samples[:min(len(samples),len(pcm))] = pcm[:len(samples)]
        levels = np.sqrt(np.mean(samples.reshape(count,400)**2,axis=1))
    def normalize(track):
        return np.clip(track/max(1,float(np.percentile(track,95))),0,1)
    return normalize(levels), normalize(motion)


def ranked_ranges(start, end, count, length, words, signals_pair, prompt):
    low, high = {"under_30":(12,28),"30_60":(30,60),"60_90":(60,90),"90_180":(90,180)}.get(length,(14,52))
    span = end-start
    width = min(span, max(low, min((low+high)/2, span/count)))
    tokens = set(re.findall(r"\w+",prompt.lower())) - {"a","the","edit","and","with","auto","clip"}
    sound, motion = signals_pair
    # A sliding window competes with one candidate per slot so long sources retain coverage.
    starts = {start+i*width for i in range(int(span/width))} | {max(start,end-width)}
    starts.update(float(t) for t in np.arange(start,max(start,end-width),max(2,width/5)))
    ordered = []
    from bisect import bisect_left
    word_starts = [w["startSec"] for w in words]
    for t in sorted(starts):
        stop = min(end,t+width)
        subset = words[bisect_left(word_starts,t):bisect_left(word_starts,stop)]
        endings = [w["endSec"] for w in subset if w["text"].endswith((".","!","?")) and w["endSec"]-t>=low]
        if endings:
            stop = min(stop,endings[-1])
        a,b = int(t-start),max(int(t-start)+1,math.ceil(stop-start))
        volume, movement = float(sound[a:b].mean()),float(motion[a:b].mean())
        phrase = " ".join(w["text"] for w in subset if w["startSec"]<stop).lower()
        match = min(1,len(tokens.intersection(re.findall(r"\w+",phrase)))/max(1,min(3,len(tokens))))
        marker = int("clip that" in phrase or "clip this" in phrase)
        score = min(99,round(10+29*volume+27*movement+12*bool(phrase)+13*match+8*marker))
        if score<=10 and span>width:
            continue
        ordered.append((score,t,stop,volume,movement,match))
    chosen = []
    for item in sorted(ordered,key=lambda r:(-r[0],r[1])):
        if all(item[2]<=r[1]+0.001 or item[1]>=r[2]-0.001 for r in chosen):
            chosen.append(item)
            if len(chosen)==count:
                break
    return chosen


def dimensions(quality,ratio):
    short = 1440 if quality=="2k" else 1080
    w,h = RATIOS[ratio]
    return round(short*w/min(w,h)/2)*2,round(short*h/min(w,h)/2)*2


def ass_time(t):
    n=max(0,round(t*100))
    return f"{n//360000}:{n//6000%60:02}:{n//100%60:02}.{n%100:02}"


def ass_text(s):
    return re.sub(r"[{}\\\r\n]"," ",str(s))


def ass_color(value,default):
    s = str(value).lstrip("#")
    if not re.fullmatch("[0-9A-Fa-f]{6}",s):
        s=default
    return "&H00"+s[4:6]+s[2:4]+s[:2]


def captions(path, clip, w, h):
    cfg=clip["captionStyle"]
    font=re.sub(r"[^a-zA-Z0-9 -]","",cfg["fontFamily"]) or "Arial"
    style=(f"Style: Main,{font},{max(10,min(200,float(cfg['fontSizePx'])))*w/500:.0f},"
           f"{ass_color(cfg['primaryColor'],'FFFFFF')},{ass_color(cfg['highlightColor'],'FACC15')},"
           f"{ass_color(cfg['strokeColor'],'000000')},&H80000000,-1,0,0,0,100,100,0,0,1,3,0,2,20,20,20,1")
    lines=["[Script Info]","ScriptType: v4.00+",f"PlayResX: {w}",f"PlayResY: {h}","[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           style,"[Events]","Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    def line(a,b,text,x,y):
        if b>a:
            lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Main,,0,0,0,,{{\\pos({int(x)},{int(y)})}}{text}")
    caption_y=float(cfg["positionYPercent"])
    boxes=clip["layout"].get("protectedRegions",[])
    if boxes:
        # With a fit layout, reserve letterbox space for captions when available.
        caption_y=95 if all(float(box.get("yPercent",0))+float(box.get("heightPercent",0))<89 for box in boxes) else 10
    if cfg["presetId"]!="none":
        words=clip["transcript"]
        size=max(1,min(4,int(cfg["wordsPerLine"])))
        for offset in range(0,len(words),size):
            group=words[offset:offset+size]
            for i,word in enumerate(group):
                chunks=[]
                for j,v in enumerate(group):
                    txt=ass_text(v["text"])
                    if cfg["uppercase"]:
                        txt=txt.upper()
                    color=cfg["highlightColor"] if i==j else cfg["primaryColor"]
                    chunks.append("{\\1c"+ass_color(color,"FFFFFF")+"&}"+txt)
                line(word["startSec"],word["endSec"]," ".join(chunks),w/2,h*caption_y/100)
    for overlay in clip["overlays"]:
        line(overlay["startSec"],overlay["endSec"],ass_text(overlay["text"]),
             w*overlay["xPercent"]/100,h*overlay["yPercent"]/100)
    path.write_text("\n".join(lines),encoding="utf-8")


def face_position(path, clip):
    """Smooth horizontal center at two-second samples. Missing detections hold the last center."""
    try:
        import cv2
    except ImportError:
        return "0.5"
    cap=cv2.VideoCapture(str(path))
    detector=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    samples=[]
    center=0.5
    try:
        for second in range(0,math.ceil(clip["durationSec"]),2):
            cap.set(cv2.CAP_PROP_POS_MSEC,1000*(clip["sourceStartSec"]+second))
            ok,img=cap.read()
            if not ok:
                break
            gray=cv2.cvtColor(cv2.resize(img,(320,max(24,round(320*img.shape[0]/img.shape[1])))),cv2.COLOR_BGR2GRAY)
            faces=detector.detectMultiScale(gray,1.1,4,minSize=(16,16))
            if len(faces):
                x,y,w,h=max(faces,key=lambda box:box[2]*box[3])
                center=(x+w/2)/320 if not samples else 0.65*center+0.35*(x+w/2)/320
            samples.append(center)
    finally:
        cap.release()
    if not samples:
        return "0.5"
    expr=f"{samples[-1]:.3f}"
    for i in reversed(range(len(samples)-1)):
        if abs(samples[i]-samples[i+1])>0.005:
            expr=f"if(lt(t,{2*(i+1)}),{samples[i]:.3f},{expr})"
    return expr


def render(source, clip, target, quality, ratio, preview=False):
    w,h=dimensions(quality,ratio)
    layout=clip["layout"]
    protected=layout.get("protectedRegions", [])
    if layout["mode"] in {"dual_screen","reaction_split"} and not protected:
        split=max(15,min(80,float(layout.get("splitRatioPercent",40))))
        panel=max(2,round(h*split/200)*2)
        center=face_position(source,clip) if layout.get("faceTracking") else "0.5"
        vf=(f"split=2[upper][lower];[upper]scale={w}:{panel}:force_original_aspect_ratio=increase:force_divisible_by=2,"
            f"crop={w}:{panel}:'max(0,min(iw-ow,iw*({center})-ow/2))':(ih-oh)/2[top];"
            f"[lower]scale={w}:{h-panel}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={w}:{h-panel}:(ow-iw)/2:(oh-ih)/2[game];[top][game]vstack")
    elif protected or layout["mode"]=="fit":
        vf=f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    else:
        center=face_position(source,clip) if layout.get("faceTracking") else "0.5"
        vf=f"scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={w}:{h}:'max(0,min(iw-ow,iw*({center})-ow/2))':(ih-oh)/2"
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        work=Path(folder)
        if not preview and (clip["transcript"] or clip["overlays"]):
            captions(work/"captions.ass",clip,w,h)
            vf+=",ass=captions.ass"
        audio=clip["audio"]
        gain=max(0,min(2,float(audio.get("voiceVolumePercent",100))/100))
        af=("highpass=f=80,dynaudnorm," if audio.get("voiceEnhance") else "")+f"volume={gain:.3f}"
        command([FFMPEG,"-v","error","-ss",clip["sourceStartSec"],*source_args(source),
                 "-t",clip["durationSec"],"-map","0:v:0","-map","0:a:0?","-vf",vf+",setsar=1",
                 "-af",af,"-c:v","libx264","-threads","3","-preset","veryfast","-crf","19",
                 "-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",
                 work/"output.mp4"],max(180,clip["durationSec"]*12),cwd=work)
        (work/"output.mp4").replace(target)


def timeline(source, clip, target, quality, ratio):
    w,h=dimensions(quality,ratio)
    root=ET.Element("fcpxml",version="1.9")
    resources=ET.SubElement(root,"resources")
    ET.SubElement(resources,"format",id="r1",name="ClipperMotion",frameDuration="1/30s",width=str(w),height=str(h))
    frames=lambda s:f"{round(s*30)}/30s"
    meta=inspect(source)
    asset=ET.SubElement(resources,"asset",id="r2",name=source.name,start="0s",duration=frames(meta["duration"]),
                        hasVideo="1",hasAudio=str(int(meta["audio"])),format="r1")
    ET.SubElement(asset,"media-rep",kind="original-media",src=source.as_uri())
    proj=ET.SubElement(ET.SubElement(ET.SubElement(root,"library"),"event",name="ClipperMotion"),"project",name=clip["title"])
    seq=ET.SubElement(proj,"sequence",format="r1",duration=frames(clip["durationSec"]),tcStart="0s",tcFormat="NDF")
    ET.SubElement(ET.SubElement(seq,"spine"),"asset-clip",ref="r2",name=clip["title"],offset="0s",
                  start=frames(clip["sourceStartSec"]),duration=frames(clip["durationSec"]))
    ET.ElementTree(root).write(target,encoding="utf-8",xml_declaration=True)
