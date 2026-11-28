"""Run with python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000."""
import asyncio
import json
import os
import re
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import jobs, media
from .auth import router as auth_router
from .storage import ROOT, initialize, modify, put, read, records, remove, uid

ORIGINS = [s.strip() for s in os.getenv("CLIPPER_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")]
LIMIT = int(os.getenv("CLIPPER_UPLOAD_BYTES", str(8*1024**3)))
Ratio = Literal["9:16","4:5","1:1","16:9"]


@asynccontextmanager
async def lifespan(app):
    initialize()
    jobs.recover()
    yield


app = FastAPI(title="ClipperMotion AI",lifespan=lifespan)
app.include_router(auth_router)
app.add_middleware(CORSMiddleware,allow_origins=ORIGINS,allow_credentials=True,
                   allow_methods=["GET","POST","PATCH","DELETE","OPTIONS"],allow_headers=["*"])
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","[::1]","testserver"])


@app.middleware("http")
async def local_browser(request: Request, call_next):
    origin=request.headers.get("origin")
    if origin and origin not in ORIGINS and origin!=str(request.base_url).rstrip("/"):
        return JSONResponse({"detail":"This origin cannot access the local studio."},status_code=403)
    return await call_next(request)


class ProjectRequest(BaseModel):
    model_config=ConfigDict(allow_inf_nan=False)
    sourceUrl: str = Field(max_length=4096)
    uploadId: str | None = None
    platform: str = "upload"
    title: str | None = Field(None,max_length=400)
    aiModel: Literal["clip_anything","podcast_talking_head","stream_highlights"]="clip_anything"
    prompt: str = Field("",max_length=3000)
    clipLength: Literal["auto","under_30","30_60","60_90","90_180"]="auto"
    aspectRatio: Ratio="9:16"
    layoutMode: Literal["auto_reframe","dual_screen","reaction_split","fill","fit"]="fit"
    exportQuality: Literal["1080p","2k"]="1080p"
    language: str = Field("auto",max_length=80)
    captionPresetId: Literal["mozi","beasty","karaoke","pod_p","simple","think_media","popline","none"]="simple"
    timeframeStartSec: float = Field(0,ge=0)
    timeframeEndSec: float = Field(0,ge=0)
    targetClipCount: int = Field(12,ge=10,le=15)
    removeSilence: bool=False
    autoCensorProfanity: bool=False
    autoBRoll: bool=False
    autoHook: bool=True


class ExportRequest(BaseModel):
    quality: Literal["1080p","2k"]="1080p"
    aspectRatio: Ratio="9:16"
    format: Literal["mp4","xml"]="mp4"
    watermark: Literal[False]=False
    edits: dict | None = None


def require(kind,key):
    value=read(kind,key)
    if value is None:
        raise HTTPException(404,f"Unknown {kind}.")
    return value


def find_clip(key):
    for p in records("project"):
        for c in p["clips"]:
            if c["id"]==key:
                return p,c
    raise HTTPException(404,"Unknown clip.")


@app.get("/health")
def health():
    return {"ok":True,"service":"ClipperMotion AI"}


@app.post("/api/uploads")
def upload(file: UploadFile):
    filename=Path(file.filename or "").name
    ext=Path(filename).suffix.lower()
    if ext not in {".mp4",".mov",".mkv",".webm"}:
        raise HTTPException(415,"Choose an MP4, MOV, MKV, or WebM video.")
    key=uid()
    folder=ROOT/"uploads"
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/(key+ext)
    size=0
    try:
        with path.open("xb") as output:
            while chunk:=file.file.read(1024*1024):
                size+=len(chunk)
                if size>LIMIT:
                    raise HTTPException(413,"Upload exceeds the configured size limit.")
                output.write(chunk)
        result=dict(uploadId=key,filename=filename,sizeBytes=size,durationSec=media.inspect(path)["duration"])
        put("upload",key,{**result,"path":str(path)})
        return result
    except Exception as exc:
        path.unlink(missing_ok=True)
        if isinstance(exc,HTTPException):
            raise
        raise HTTPException(422,f"Could not read this video: {exc}") from exc


@app.post("/api/projects/probe-url")
def probe(body:dict):
    try:
        return media.probe_url(body.get("url",""))
    except Exception as exc:
        raise HTTPException(422,str(exc)) from exc


@app.post("/api/projects")
def create(body:ProjectRequest):
    if body.platform=="upload" or body.uploadId:
        require("upload",body.uploadId or "")
    else:
        try:
            media.platform(body.sourceUrl)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
    if body.timeframeEndSec and body.timeframeEndSec<=body.timeframeStartSec:
        raise HTTPException(422,"End must be later than start.")
    return {"project":jobs.new_project(body.model_dump())}


@app.get("/api/projects")
def list_projects():
    return {"projects":records("project")}


@app.get("/api/projects/{key}")
def project(key:str):
    return {"project":require("project",key)}


@app.get("/api/projects/{key}/events")
async def events(key:str, request:Request):
    require("project",key)
    async def stream():
        previous=None
        while not await request.is_disconnected():
            p=read("project",key)
            if not p:
                return
            state=(p["status"],p["progressPercent"],p["statusMessage"],len(p["clips"]))
            if state!=previous:
                data={"stage":p["status"],"progress":p["progressPercent"],"message":p["statusMessage"],"project":p}
                yield "data: "+json.dumps(data)+"\n\n"
                previous=state
            if p["status"] in ("completed","failed"):
                return
            await asyncio.sleep(.6)
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})


@app.post("/api/projects/{key}/retry")
def retry(key:str):
    def start(p):
        if p["status"]!="failed":
            raise HTTPException(409,"Only a failed job can be retried.")
        p.update(status="fetching",statusMessage="Resuming job")
    require("project",key)
    p=modify("project",key,start)
    jobs.pool.submit(jobs.analyze,key)
    return {"project":p}


@app.delete("/api/projects/{key}")
def delete_project(key:str):
    p=require("project",key)
    active=any(j["projectId"]==key and j["status"] in ("rendering","queued") for j in records("export"))
    if p["status"] not in ("completed","failed") or active:
        raise HTTPException(409,"Wait for the running job before deleting this project.")
    for kind in ("project","analysis","request","source"):
        remove(kind,key)
    folder=ROOT/"projects"/p["id"]
    if folder.is_dir():
        shutil.rmtree(folder)
    return {"ok":True}


@app.get("/api/clips/{key}")
def clip(key:str):
    p,c=find_clip(key)
    return {"clip":c,"project":p}


EDITABLE={"title","sourceStartSec","sourceEndSec","transcript","captionStyle","layout","bRoll","overlays","audio",
          "feedback","exportQuality","hookText","description","hashtags"}
def edit_clip(clip, patch, source_duration):
    import math
    for key in EDITABLE.intersection(patch):
        if isinstance(clip.get(key),dict):
            if not isinstance(patch[key],dict):
                raise HTTPException(422,"Invalid editor settings.")
            clip[key]={**clip[key],**patch[key]}
        else:
            clip[key]=patch[key]
    a,b=clip["sourceStartSec"],clip["sourceEndSec"]
    if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in (a,b)) or not 0<=a<b<=source_duration+.001:
        raise HTTPException(422,"Trim points must be within the source.")
    clip["durationSec"]=b-a
    if clip["layout"].get("aspectRatio") not in media.RATIOS:
        raise HTTPException(422,"Unknown aspect ratio.")
    if not isinstance(clip["transcript"],list) or len(clip["transcript"])>20000:
        raise HTTPException(422,"Invalid transcript.")
    for w in clip["transcript"]:
        if not isinstance(w,dict) or not isinstance(w.get("text"),str) or not all(
                isinstance(w.get(k),(int,float)) and math.isfinite(w[k]) for k in ("startSec","endSec")):
            raise HTTPException(422,"Invalid timed word.")
    return clip


@app.patch("/api/clips/{key}")
def patch_clip(key:str,body:dict):
    p,_=find_clip(key)
    def change(project):
        item=next(c for c in project["clips"] if c["id"]==key)
        edit_clip(item,body,project["durationSec"])
    updated=modify("project",p["id"],change)
    return {"clip":next(c for c in updated["clips"] if c["id"]==key)}


@app.get("/api/media/{project_id}/{filename}")
def media_file(project_id:str,filename:str):
    p=require("project",project_id)
    if not re.fullmatch(r"[0-9a-f]{32}\.(jpg|mp4)",filename) or not any(c["id"]==filename.split(".")[0] for c in p["clips"]):
        raise HTTPException(404)
    return FileResponse(ROOT/"projects"/p["id"]/filename)


@app.post("/api/clips/{key}/export")
def export(key:str,body:ExportRequest):
    p,c=find_clip(key)
    settings=body.model_dump(exclude={"edits"})
    if body.edits:
        c=edit_clip(c,body.edits,p["durationSec"])
    job=uid()
    status=dict(jobId=job,projectId=p["id"],status="queued",quality=body.quality,format=body.format,
                progress=0,watermark=False)
    put("export-request",job,dict(project=p["id"],clip=c,settings=settings))
    put("export",job,status)
    jobs.pool.submit(jobs.render_export,job,p["id"],c,settings)
    return status


@app.get("/api/exports/{key}")
def export_status(key:str):
    return require("export",key)


@app.get("/api/downloads/{key}")
def download_file(key:str):
    j=require("export",key)
    require("project",j["projectId"])
    if j["status"]!="ready":
        raise HTTPException(409,"The export is not ready.")
    name=j["jobId"]+"."+j["format"]
    return FileResponse(ROOT/"projects"/j["projectId"]/name,filename="ClipperMotion-"+name)


@app.post("/api/clips/{key}/broll/suggest")
def broll(key:str,body:dict):
    p,c=find_clip(key)
    start=max(0,min(float(body.get("timestampSec",0)),c["durationSec"]))
    terms=set(str(body.get("prompt","")).lower().split())
    alternatives=sorted((other for other in p["clips"] if other["id"]!=key),
        key=lambda other:len(terms.intersection(other["title"].lower().split())),reverse=True)
    return {"segments":[dict(id=uid(),title=other["title"],startSec=start,endSec=min(c["durationSec"],start+3),
                            thumbnailUrl=other["thumbnailUrl"],videoUrl=other["videoUrl"],sourceClipId=other["id"],
                            style="full",source="uploaded") for other in alternatives[:3] if start<c["durationSec"]]}


def collection(path,kind,envelope):
    def listing():
        return {envelope:records(kind)}
    def save(body:dict):
        key=body.get("id") or uid()
        if not isinstance(key,str) or len(key)>160:
            raise HTTPException(422,"Invalid identifier.")
        return put(kind,key,{**body,"id":key})
    app.add_api_route(path,listing,methods=["GET"],name=f"list_{kind}")
    app.add_api_route(path,save,methods=["POST"],name=f"save_{kind}")


collection("/api/templates","template","templates")
collection("/api/calendar","post","posts")
collection("/api/assets","asset","assets")


@app.delete("/api/calendar/{key}")
def delete_post(key:str):
    require("post",key)
    remove("post",key)
    return {"ok":True}


@app.post("/api/projects/{key}/rank")
def rank(key:str,body:dict):
    """Retune a saved analysis without retranscribing, reading media, or mutating clips."""
    import numpy as np
    p=require("project",key)
    analysis=require("analysis",key)
    if "sound" not in analysis:
        raise HTTPException(409,"No saved signal tracks exist for this analysis.")
    preset=body.get("preset","balanced")
    weights={"balanced":(1,1),"speech":(1.4,.5),"gameplay":(.65,1.4),"reaction":(1.3,1.1)}
    if preset not in weights:
        raise HTTPException(422,"Unknown ranking preset.")
    a,b=weights[preset]
    tracks=(np.clip(np.array(analysis["sound"])*a,0,1),np.clip(np.array(analysis["motion"])*b,0,1))
    request=require("request",key)
    spans=media.ranked_ranges(p["timeframeStartSec"],p["timeframeEndSec"],request["targetClipCount"],
                              request["clipLength"],analysis["words"],tracks,str(body.get("prompt",p["prompt"])))
    return {"preset":preset,"candidates":[dict(score=r[0],startSec=r[1],endSec=r[2],
             evidence={"sound":r[3],"motion":r[4],"keywordMatch":r[5]}) for r in spans]}


@app.post("/api/clips/{key}/variants")
def variant(key:str,body:dict):
    import copy
    p,c=find_clip(key)
    duplicate=edit_clip(copy.deepcopy(c),body,p["durationSec"])
    duplicate["id"]=uid()
    duplicate["parentClipId"]=key
    duplicate["createdAt"]=jobs.now()
    duplicate["title"]=body.get("title",c["title"]+" (alternate edit)")
    def append(project):
        duplicate["index"]=max((item["index"] for item in project["clips"]),default=0)+1
        project["clips"].append(duplicate)
    modify("project",p["id"],append)
    return {"clip":duplicate}


@app.get("/api/projects/{key}/moments")
def moments(key:str,q:str):
    p=require("project",key)
    query=q.casefold().split()
    if not query:
        raise HTTPException(422,"Enter a word or phrase.")
    words=require("analysis",key)["words"]
    matches=[]
    for index in range(len(words)-len(query)+1):
        segment=words[index:index+len(query)]
        if [w["text"].casefold().strip(".,!?:;") for w in segment]==query:
            matches.append({"startSec":segment[0]["startSec"],"endSec":segment[-1]["endSec"],
                            "clipIds":[c["id"] for c in p["clips"] if c["sourceStartSec"]<=segment[0]["startSec"]<c["sourceEndSec"]]})
    return {"matches":matches}
