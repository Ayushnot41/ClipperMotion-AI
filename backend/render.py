"""Render a saved edit using only server-owned media and numeric filter parameters."""
import math
import re
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .media import FFMPEG, command, inspect


def number(value, low, high):
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("Expected a finite number.")
    return min(high, max(low, n))


def dimensions(ratio, quality):
    unit = 1440 if quality == "2k" else 1080
    return {"9:16": (unit, unit*16//9), "16:9": (unit*16//9, unit),
            "4:5": (unit, unit*5//4), "1:1": (unit,unit)}[ratio]


def color(hexcode):
    h = str(hexcode).lstrip("#")
    if not re.fullmatch("[0-9a-fA-F]{6}", h):
        raise ValueError("Invalid caption color.")
    return "&H" + h[4:6]+h[2:4]+h[:2]+"&"


def safe_text(text):
    return str(text).replace("\\","＼").replace("{","｛").replace("}","｝").replace("\n"," ").replace("\r"," ")


def clock(t):
    cs = max(0, round(t*100))
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"


def subtitles(clip, w, h):
    cfg, words = clip["captionStyle"], clip["transcript"]
    font = re.sub(r"[^A-Za-z0-9 _-]", "",cfg["fontFamily"])[:80] or "Arial"
    size = round(number(cfg["fontSizePx"], 8, 120)*w/360)
    content = [f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 2",
               "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
               f"Style: Main,{font},{size},{color(cfg['primaryColor'])[:-1]},&H00FFFFFF,{color(cfg['strokeColor'])[:-1]},&H80000000,-1,0,0,0,100,100,0,0,1,3,1,5,20,20,20,1",
               "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    def line(layer, a, b, txt):
        a,b=max(0,a),min(clip["durationSec"],b)
        if b>a:
            content.append(f"Dialogue: {layer},{clock(a)},{clock(b)},Main,,0,0,0,,{txt}")
    if cfg["presetId"] != "none":
        y = round(h*number(cfg["positionYPercent"],5,95)/100)
        k = int(number(cfg["wordsPerLine"],1,4))
        for pos, word in enumerate(words):
            parts=[]
            for j, other in enumerate(words[pos//k*k:pos//k*k+k]):
                txt=safe_text(other["text"])
                if cfg["uppercase"]:
                    txt=txt.upper()
                active = j == pos%k
                tint = color(cfg["highlightColor"] if active else cfg["primaryColor"])
                pop = r"\fscx110\fscy110\t(0,120,\fscx100\fscy100)" if active and cfg["animation"] in ("bounce","pop") else ""
                parts.append("{\\rMain\\c"+tint+pop+"}"+txt)
            line(0, word["startSec"], word["endSec"],f"{{\\pos({w//2},{y})}}"+" ".join(parts))
    for overlay in clip["overlays"]:
        x=round(w*number(overlay["xPercent"],0,100)/100)
        y=round(h*number(overlay["yPercent"],0,100)/100)
        line(1,overlay["startSec"],overlay["endSec"],f"{{\\pos({x},{y})\\c{color(overlay['accentColor'])}}}"+safe_text(overlay["text"]))
    return "\n".join(content)+"\n"


def face_samples(path, start, duration):
    import cv2
    detector=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    cap=cv2.VideoCapture(str(path))
    points=[]
    try:
        for t in range(0,math.ceil(duration),2):
            cap.set(cv2.CAP_PROP_POS_MSEC,(start+t)*1000)
            ok,frame=cap.read()
            if not ok:
                continue
            h,w = frame.shape[:2]
            gray=cv2.cvtColor(cv2.resize(frame,(480,max(1,int(480*h/w)))),cv2.COLOR_BGR2GRAY)
            boxes=detector.detectMultiScale(gray,1.1,4,minSize=(12,12))
            if len(boxes):
                x,y,bw,bh=max(boxes,key=lambda b:int(b[2])*int(b[3]))
                cx,cy=(x+bw/2)/gray.shape[1],(y+bh/2)/gray.shape[0]
                if points:
                    cx,cy=.6*points[-1][1]+.4*cx,.6*points[-1][2]+.4*cy
                points.append((t,cx,cy))
    finally:
        cap.release()
    return points


def track_expr(points, axis):
    expr=f"{points[0][axis]:.4f}"
    for (a,*p),(b,*q) in zip(points,points[1:]):
        delta=q[axis-1]-p[axis-1]
        expr+=f"+({delta:.4f})*clip((t-{a})/{b-a},0,1)"
    return expr


def layout_filter(layout,w,h,points):
    fit=f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
    mode=layout["mode"]
    if mode=="fit" or (mode=="auto_reframe" and not points):
        return "[0:v:0]"+fit
    cx=track_expr(points,1) if points else ".5"
    cy=track_expr(points,2) if points else ".5"
    crop=f"x='clip(iw*({cx})-ow/2,0,iw-ow)':y='clip(ih*({cy})-oh/2,0,ih-oh)'"
    if mode in ("dual_screen","reaction_split"):
        top=2*round(h*number(layout["splitRatioPercent"],25,55)/200)
        box=layout["camBox"]
        bw=number(box["widthPercent"],1,100)/100
        bh=number(box["heightPercent"],1,100)/100
        left=number(box["xPercent"],0,100)/100
        up=number(box["yPercent"],0,100)/100
        if points:
            cam=f"crop=iw*{bw}:ih*{bh}:{crop}"
        else:
            cam=f"crop=iw*{bw}:ih*{bh}:iw*{min(left,1-bw)}:ih*{min(up,1-bh)}"
        return (f"[0:v:0]split=2[cam][game];[cam]{cam},scale={w}:{top}:force_original_aspect_ratio=increase,crop={w}:{top},setsar=1[c];"
                f"[game]scale={w}:{h-top}:force_original_aspect_ratio=decrease,pad={w}:{h-top}:(ow-iw)/2:(oh-ih)/2,setsar=1[g];[c][g]vstack")
    return f"[0:v:0]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:{crop}"


def cuts_for(clip):
    words=clip["transcript"]
    audio=clip["audio"]
    cuts=[]
    for i,word in enumerate(words):
        if audio.get("removeFillerWords") and re.fullmatch(r"(?i)(um+|uh+|erm)[,.!?]?",word["text"]):
            cuts.append((word["startSec"],word["endSec"]))
        if i and audio.get("removeSilence"):
            a,b=words[i-1]["endSec"]+.12,word["startSec"]-.12
            if b-a>=number(audio["silenceThresholdSec"],.1,10):
                cuts.append((a,b))
    return cuts


def render(source, clip, quality, ratio, output, *, raw_preview=False, assets=None):
    w,h=dimensions(ratio,quality)
    source=Path(source).resolve()
    meta=inspect(source)
    start,dur=clip["sourceStartSec"],clip["durationSec"]
    layout=clip["layout"]
    points=[]
    if layout["faceTracking"] and layout["mode"] in ("auto_reframe","dual_screen","reaction_split"):
        points=face_samples(source,start,dur)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder=Path(temp)
        graph=layout_filter(layout,w,h,points)+",setsar=1,fps=30"
        args=[FFMPEG,"-nostdin","-y","-loglevel","error","-ss",start,"-t",dur,"-i",source]
        audio_index=0
        if not meta["audio"]:
            args.extend(["-f","lavfi","-t",dur,"-i","anullsrc=r=48000:cl=stereo"])
            audio_index=1
        aud=f"[{audio_index}:a:0]aresample=48000"
        if not raw_preview:
            for i,br in enumerate(clip["bRoll"]):
                asset=(assets or {}).get(br.get("assetId"))
                if not asset:
                    raise ValueError("Choose an uploaded video for this B-roll segment.")
                n=audio_index+1+i
                args.extend(["-stream_loop","-1","-t",dur,"-i",asset])
                full=br["style"]=="full"
                ow,oh=(w,h) if full else (w//2//2*2,h//3//2*2)
                a,b=number(br["startSec"],0,dur),number(br["endSec"],0,dur)
                graph+=f"[base{i}];[{n}:v]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh}[br{i}];[base{i}][br{i}]overlay=(W-w)/2:0:enable='between(t,{a},{b})'"
            if clip["transcript"] or clip["overlays"]:
                (folder/"captions.ass").write_text(subtitles(clip,w,h),encoding="utf-8-sig")
                graph+=",ass=captions.ass"
            config=clip["audio"]
            aud+=f",volume={number(config['voiceVolumePercent'],0,200)/100}"
            if config.get("voiceEnhance"):
                aud+=",highpass=f=70,acompressor"
            if config.get("autoCensorProfanity"):
                for word in clip["transcript"]:
                    if re.search(r"\b(fuck\w*|shit\w*|bitch)\b",word["text"],re.I):
                        aud+=f",volume=0:enable='between(t,{float(word['startSec'])},{float(word['endSec'])})'"
            cuts=cuts_for(clip)
            if cuts:
                expr="+".join(f"between(t,{a:.4f},{b:.4f})" for a,b in cuts)
                graph+=f",select='not({expr})',setpts=N/(30*TB)"
                aud+=f",asetnsamples=n=480,aselect='not({expr})',asetpts=N/SR/TB"
        (folder/"filters.txt").write_text(graph+"[v];"+aud+"[a]",encoding="utf-8")
        tmp=folder/"output.mp4"
        command([*args,"-filter_complex_threads",2,"-filter_complex_script","filters.txt","-map","[v]","-map","[a]",
                 "-t",dur,"-c:v","libx264","-preset","veryfast","-crf",19,"-threads",4,"-pix_fmt","yuv420p",
                 "-c:a","aac","-b:a","160k","-movflags","+faststart",tmp],cwd=folder)
        actual=inspect(tmp)
        if (actual["width"],actual["height"])!=(w,h):
            raise ValueError("Export dimensions did not match the requested format.")
        tmp.replace(output)
        return actual


def timeline(source,clip,quality,ratio,path):
    meta=inspect(source)
    w,h=dimensions(ratio,quality)
    root=ET.Element("fcpxml",version="1.9")
    res=ET.SubElement(root,"resources")
    for name,width,height in [("r1",w,h),("r2",meta["width"],meta["height"])]:
        ET.SubElement(res,"format",id=name,frameDuration="1/30s",width=str(width),height=str(height))
    sec=lambda t:f"{round(t*30)}/30s"
    asset=ET.SubElement(res,"asset",id="r3",name=source.name,start="0s",duration=sec(meta["durationSec"]),
                        hasVideo="1",hasAudio=str(int(meta["audio"])),format="r2")
    ET.SubElement(asset,"media-rep",kind="original-media",src=source.resolve().as_uri())
    event=ET.SubElement(ET.SubElement(root,"library"),"event",name="ClipperMotion")
    sequence=ET.SubElement(ET.SubElement(event,"project",name=clip["title"]),"sequence",format="r1",duration=sec(clip["durationSec"]))
    ET.SubElement(ET.SubElement(sequence,"spine"),"asset-clip",ref="r3",name=clip["title"],
                  offset="0s",start=sec(clip["sourceStartSec"]),duration=sec(clip["durationSec"]))
    path.write_bytes(ET.tostring(root,encoding="utf-8",xml_declaration=True))

