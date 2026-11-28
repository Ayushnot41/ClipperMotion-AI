"""Background analysis jobs with durable per-clip progress."""
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import media
from .storage import ROOT, modify, put, read, records, uid

logger = logging.getLogger(__name__)
pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="clipper")
BASE = os.getenv("CLIPPER_PUBLIC_URL", "http://localhost:8000").rstrip("/")


def now():
    return datetime.now(timezone.utc).isoformat()


def update(project_id, stage, progress, message, **extra):
    return modify("project", project_id, lambda p: p.update(
        status=stage, progressPercent=progress, statusMessage=message, **extra))


def new_project(payload):
    key = uid()
    p = {field: payload[field] for field in ("sourceUrl", "platform", "aiModel", "prompt", "aspectRatio",
         "layoutMode", "exportQuality", "language", "captionPresetId", "timeframeStartSec", "timeframeEndSec")}
    p.update(id=key, title=payload.get("title") or "Processing video", channelName="", thumbnailUrl="",
             durationSec=0, status="fetching", progressPercent=0, statusMessage="Opening source",
             clips=[], createdAt=now())
    put("request", key, payload)
    put("project", key, p)
    pool.submit(analyze, key)
    return p


def words_for_clip(words, start, end):
    return [dict(id=uid(), text=w["text"], startSec=round(max(0,w["startSec"]-start),3),
                 endSec=round(min(end,w["endSec"])-start,3))
            for w in words if w["startSec"] < end and w["endSec"] > start]


def make_clip(key, index, project, request, candidate, words):
    score,start,end,volume,motion,match = candidate
    transcript = words_for_clip(words,start,end)
    quote = " ".join(w["text"] for w in transcript[:12])
    title = quote or f"{project['title']} · {int(start)//60}:{int(start)%60:02}"
    return dict(id=uid(), projectId=key, index=index, title=title, hookText=quote,
                description=f"Source segment from {start:.1f} to {end:.1f} seconds.", hashtags=[],
                sourceStartSec=start, sourceEndSec=end, durationSec=end-start, thumbnailUrl="",
                previewGradient="from-indigo-800 to-zinc-950", transcript=transcript, overlays=[], bRoll=[],
                virality=dict(overall=score, hook=round(volume*99), flow=round(99*bool(transcript)),
                              engagement=round(motion*99), trendFit=round(match*99),
                              reason=f"Audio {volume:.0%}, scene movement {motion:.0%}, prompt keyword match {match:.0%}."),
                captionStyle=dict(presetId=project["captionPresetId"],fontFamily="Arial",fontSizePx=32,
                    uppercase=False,primaryColor="#ffffff",highlightColor="#facc15",strokeColor="#000000",
                    positionYPercent=78,wordsPerLine=3,autoEmojis=False,animation="karaoke"),
                layout=dict(mode=project["layoutMode"],aspectRatio=project["aspectRatio"],
                    faceTracking=project["layoutMode"] in ("auto_reframe","reaction_split","dual_screen"),
                    objectTracking=False,splitRatioPercent=50,safeZoneOverlay=False,
                    camBox=dict(xPercent=4,yPercent=4,widthPercent=30,heightPercent=25,
                                borderRadiusPx=0,borderColor="#ffffff",borderWidthPx=0)),
                audio=dict(voiceEnhance=False,removeSilence=False,silenceThresholdSec=1,
                    autoCensorProfanity=False,removeFillerWords=False,backgroundMusicTitle=None,
                    musicVolumePercent=0,voiceVolumePercent=100),exportQuality=project["exportQuality"],
                watermark=False,createdAt=now())


def analyze(key):
    try:
        request=read("request",key)
        folder=ROOT/"projects"/key
        folder.mkdir(parents=True,exist_ok=True)
        upload=read("upload",request.get("uploadId") or "")
        source=read("source",key)
        if source and Path(source["path"]).is_file():
            path=Path(source["path"])
        elif upload:
            path=Path(upload["path"])
        else:
            remote=media.probe_url(request["sourceUrl"])
            update(key,"fetching",3,"Downloading source",title=remote["title"],channelName=remote["channel"],
                   thumbnailUrl=remote["thumbnailUrl"],platform=remote["platform"])
            path=media.download(request["sourceUrl"],folder,remote)
        meta=media.inspect(path)
        put("source",key,{"path":str(path)})
        start=request["timeframeStartSec"]
        end=min(meta["duration"],request["timeframeEndSec"] or meta["duration"])
        if end<=start:
            raise ValueError("The selected time range is outside the source.")
        project=update(key,"transcribing",12,"Analyzing speech",durationSec=meta["duration"],
                       timeframeStartSec=start,timeframeEndSec=end)
        analysis=read("analysis",key)
        if not analysis:
            words=media.transcribe(path,project["language"],start,end,meta["audio"])
            update(key,"analyzing",35,"Ranking audio, speech, and visual changes")
            tracks=media.signals(path,start,end,meta["audio"])
            ranges=media.ranked_ranges(start,end,request["targetClipCount"],request["clipLength"],
                                       words,tracks,project["prompt"])
            analysis={"words":words,"candidates":ranges,"sound":tracks[0].round(4).tolist(),
                      "motion":tracks[1].round(4).tolist()}
            put("analysis",key,analysis)
        candidates=analysis["candidates"]
        if not candidates:
            raise ValueError("No distinct highlights were detected in the selected range.")
        existing=read("project",key)["clips"]
        errors=[]
        for i,candidate in enumerate(candidates,1):
            if any(c["index"]==i for c in existing):
                continue
            update(key,"rendering",45+int(53*(i-1)/len(candidates)),f"Rendering clip {i} of {len(candidates)}")
            clip=make_clip(key,i,project,request,candidate,analysis["words"])
            try:
                media.render(path,clip,folder/(clip["id"]+".mp4"),clip["exportQuality"],project["aspectRatio"],preview=True)
                media.command([media.FFMPEG,"-v","error","-i",folder/(clip["id"]+".mp4"),"-frames:v","1",
                               "-vf","scale=320:-2",folder/(clip["id"]+".jpg")],60)
            except Exception as exc:
                errors.append(f"Clip {i}: {exc}")
                continue
            clip["evidence"]={"sourceStartSec":candidate[1],"sourceEndSec":candidate[2],
                              "sound":float(candidate[3]),"motion":float(candidate[4]),"keywordMatch":float(candidate[5])}
            clip["videoUrl"]=f"{BASE}/api/media/{key}/{clip['id']}.mp4"
            clip["thumbnailUrl"]=f"{BASE}/api/media/{key}/{clip['id']}.jpg"
            modify("project",key,lambda p: p["clips"].append(clip))
        delivered=len(read("project",key)["clips"])
        if errors:
            raise ValueError(f"{delivered} clips available. "+"; ".join(errors)[:350])
        update(key,"completed",100,f"{delivered} distinct clips ready of {request['targetClipCount']} requested.")
    except Exception as exc:
        logger.exception("Project %s failed",key)
        if read("project",key):
            update(key,"failed",100,str(exc)[:500])


def render_export(job_id,project_id,clip,settings):
    try:
        modify("export",job_id,lambda j:j.update(status="rendering",progress=5))
        path=Path(read("source",project_id)["path"])
        target=ROOT/"projects"/project_id/(job_id+"."+settings["format"])
        export=media.timeline if settings["format"]=="xml" else media.render
        export(path,clip,target,settings["quality"],settings["aspectRatio"])
        modify("export",job_id,lambda j:j.update(status="ready",progress=100,
                downloadUrl=f"/api/downloads/{job_id}"))
    except Exception as exc:
        logger.exception("Export %s failed",job_id)
        modify("export",job_id,lambda j:j.update(status="failed",error=str(exc)[:500]))


def recover():
    for p in records("project"):
        if p["status"] not in {"completed","failed"}:
            pool.submit(analyze,p["id"])
    for j in records("export"):
        if j["status"] in {"rendering","queued"}:
            work=read("export-request",j["jobId"])
            if work:
                pool.submit(render_export,j["jobId"],work["project"],work["clip"],work["settings"])
