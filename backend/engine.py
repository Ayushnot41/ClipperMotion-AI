import hashlib
import json
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import analysis, media
from .render import render, timeline
from .storage import ROOT, modify, put, read, records, uid

PRESETS=json.loads(Path(__file__).with_name("captions.json").read_text(encoding="utf-8"))
PUBLIC="http://localhost:8000"
pool=None
gate=threading.RLock()
active=set()


def now():
    return datetime.now(timezone.utc).isoformat()


def submit(kind,key):
    with gate:
        if (kind,key) in active:
            return
        active.add((kind,key))
        pool.submit(work,kind,key)


def start(base):
    global pool,PUBLIC
    PUBLIC=base.rstrip("/")
    pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="clipper")
    for p in records("project"):
        if p["status"] not in ("completed","failed"):
            submit("project",p["id"])
    for j in records("export"):
        if j["status"] in ("queued","rendering"):
            submit("export",j["jobId"])


def work(kind,key):
    try:
        if kind=="project":
            process(key)
        else:
            export(key)
    except Exception as exc:
        if read(kind,key):
            msg=str(exc)[:2200] or type(exc).__name__
            modify(kind,key,lambda row:row.update(status="failed",statusMessage=msg,error=msg))
    finally:
        with gate:
            active.discard((kind,key))


def folder(pid):
    return ROOT/"projects"/pid


def project_stage(pid,stage,percent,message,**data):
    return modify("project",pid,lambda p:p.update(status=stage,progressPercent=percent,statusMessage=message,**data))


def source(pid):
    entry=read("source",pid)
    if not entry:
        raise ValueError("Source media is unavailable.")
    return Path(entry["path"])


def build_clip(pid,index,settings,candidate):
    score,a,b,words,_=candidate
    title=" ".join(w["text"] for w in words[:10]) or f"Action at {int(a)//60}:{int(a)%60:02}"
    text=" ".join(w["text"] for w in words)
    cid=f"{pid}-{index}"
    reason="Complete speech excerpt ranked by its opening, audio level and screen activity." if words else "Visible action with a lead-in and a change in screen activity."
    rate=round(99*score)
    return dict(id=cid,projectId=pid,index=index,title=title,hookText=title,description=text or reason,
                hashtags=[],sourceStartSec=a,sourceEndSec=b,durationSec=b-a,thumbnailUrl="",previewGradient="from-zinc-900 to-violet-950",
                virality=dict(overall=rate,hook=round(99*min(1,score+.05)),flow=90 if words else 60,
                              engagement=rate,trendFit=0,reason=reason),
                transcript=[{**w,"startSec":w["startSec"]-a,"endSec":w["endSec"]-a} for w in words],
                captionStyle=PRESETS[settings["captionPresetId"]],
                layout=dict(mode=settings["layoutMode"],aspectRatio=settings["aspectRatio"],faceTracking=True,objectTracking=False,
                            splitRatioPercent=35,safeZoneOverlay=False,camBox=dict(xPercent=0,yPercent=0,widthPercent=32,
                            heightPercent=32,borderRadiusPx=0,borderColor="#FFFFFF",borderWidthPx=0)),
                audio=dict(voiceEnhance=True,removeSilence=settings["removeSilence"],silenceThresholdSec=.6,
                           autoCensorProfanity=settings["autoCensorProfanity"],removeFillerWords=False,
                           backgroundMusicTitle=None,musicVolumePercent=15,voiceVolumePercent=100),
                bRoll=[],overlays=([dict(id=uid(),label="Hook",kind="hook_banner",text=title,xPercent=50,
                                         yPercent=12,startSec=0,endSec=min(3,b-a),accentColor="#FFFFFF")] if settings["autoHook"] else []),
                exportQuality=settings["exportQuality"],watermark=False,revision=1,createdAt=now())


def job_for(clip,owner,quality,ratio,fmt):
    snapshot={k:v for k,v in clip.items() if k not in ("videoUrl","thumbnailUrl","downloadUrl","renderError","feedback")}
    fingerprint=json.dumps([snapshot,quality,ratio,fmt],sort_keys=True,ensure_ascii=False).encode()
    jid=hashlib.sha256(fingerprint).hexdigest()
    with gate:
        job=read("export",jid)
        if not job or job["status"]=="failed":
            job=put("export",jid,dict(jobId=jid,projectId=clip["projectId"],owner=owner,status="queued",progress=0,
                                     quality=quality,ratio=ratio,format=fmt,watermark=False,snapshot=snapshot))
    return job


def export(jid):
    j=read("export",jid)
    if j["status"]=="ready":
        return
    modify("export",jid,lambda r:r.update(status="rendering",progress=10))
    pid=j["projectId"]
    ext="fcpxml" if j["format"]=="xml" else "mp4"
    out=folder(pid)/(jid+"."+ext)
    clip=j["snapshot"]
    if j["format"]=="xml":
        timeline(source(pid),clip,j["quality"],j["ratio"],out)
        metadata={}
    else:
        assets={r["id"]:r["path"] for r in records("upload") if r["owner"]==j["owner"]}
        metadata=render(source(pid),clip,j["quality"],j["ratio"],out,assets=assets)
    modify("export",jid,lambda r:r.update(status="ready",progress=100,path=str(out),
                                          downloadUrl=f"{PUBLIC}/api/exports/{jid}/download",metadata=metadata))


def process(pid):
    project=read("project",pid)
    settings=project["settings"]
    dest=folder(pid)
    dest.mkdir(parents=True,exist_ok=True)
    if not read("source",pid):
        project_stage(pid,"fetching",4,"Opening source media")
        if settings["uploadId"]:
            upload=read("upload",settings["uploadId"])
            src=Path(upload["path"])
            info={"title":upload["filename"],"channel":"Local upload","platform":"upload"}
        else:
            info=media.probe_url(settings["sourceUrl"])
            src=media.download(settings["sourceUrl"],dest,info)
        meta=media.inspect(src)
        put("source",pid,dict(path=str(src),info=info,**meta))
    entry=read("source",pid)
    src=Path(entry["path"])
    a=settings["timeframeStartSec"]
    b=min(entry["durationSec"],settings["timeframeEndSec"] or entry["durationSec"])
    if a>=b:
        raise ValueError("The selected time range is outside the source.")
    project_stage(pid,"transcribing",15,"Measuring speech and screen activity",durationSec=entry["durationSec"],
                  title=settings.get("title") or entry["info"]["title"],channelName=entry["info"]["channel"],
                  platform=entry["info"]["platform"],timeframeEndSec=b)
    if not read("selection",pid):
        activity=read("activity",pid)
        if activity is None:
            motion,energy=analysis.measure(src,a,b,entry["audio"])
            activity=put("activity",pid,dict(motion=motion.tolist(),energy=energy.tolist()))
        words=[]
        # Checkpoint at natural pauses, and reuse complete chunks after interruption.
        cursor=a
        while cursor<b and max(activity["energy"],default=0)>.0001:
            stop=min(b,cursor+600)
            if stop<b:
                lo=max(1,int(stop-a)-20)
                hi=min(len(activity["energy"]),int(stop-a)+21)
                stop=a+min(range(lo,hi),key=lambda i:activity["energy"][i])
            key=f"{pid}-{cursor}"
            part=read("speech",key)
            if part is None:
                ws,lang=analysis.transcribe(src,cursor,stop,settings["language"],dest)
                part=put("speech",key,dict(words=ws,language=lang,projectId=pid,id=key))
            words.extend(part["words"])
            cursor=stop
        project_stage(pid,"analyzing",43,"Ranking distinct moments")
        picks=analysis.rank(words,activity["motion"],activity["energy"],a,b,settings)
        clips=[build_clip(pid,i+1,settings,c) for i,c in enumerate(picks)]
        put("selection",pid,{"clips":clips})
    clips=read("selection",pid)["clips"]
    project_stage(pid,"reframing",52,f"Selected {len(clips)} distinct moments",selectedCount=len(clips))
    ready=[]
    failures=[]
    for i,c in enumerate(clips):
        project_stage(pid,"rendering",55+int(43*i/len(clips)),f"Rendering clip {i+1} of {len(clips)}")
        try:
            img=dest/(c["id"]+".jpg")
            if not img.exists():
                media.command([media.FFMPEG,"-loglevel","error","-ss",c["sourceStartSec"],"-i",src,"-frames:v",1,"-vf","scale=480:-2","-y",img])
            c["thumbnailUrl"]=f"{PUBLIC}/api/clips/{c['id']}/thumbnail"
            job=job_for(c,project["owner"],c["exportQuality"],c["layout"]["aspectRatio"],"mp4")
            export(job["jobId"])
            c["downloadUrl"]=read("export",job["jobId"])["downloadUrl"]
            c["videoUrl"]=c["downloadUrl"]+"?inline=true"
            ready.append(c)
        except Exception as exc:
            failures.append({"clipId":c["id"],"error":str(exc)[:1500]})
        project_stage(pid,"rendering",55+int(43*(i+1)/len(clips)),"Rendering selected clips",clips=ready,renderedCount=len(ready),failures=failures)
    shortfall="" if len(clips)>=10 else f"Only {len(clips)} distinct moments qualified in the selected footage."
    msg=f"{len(ready)} clips ready. {shortfall}".strip()
    if failures:
        msg+=f" {len(failures)} render(s) failed: {failures[0]['error']}"
    project_stage(pid,"failed" if failures else "completed",100,msg,clips=ready,shortfallReason=shortfall,
                  thumbnailUrl=ready[0]["thumbnailUrl"] if ready else "",renderedCount=len(ready),failures=failures)

