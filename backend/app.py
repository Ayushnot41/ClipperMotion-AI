import asyncio
import json
import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, engine, media
from .models import Edit, Export, Settings, edited
from .storage import ROOT, initialize, modify, put, read, records, remove, uid

ORIGINS=["http://localhost:3000","http://127.0.0.1:3000"]
if os.getenv("CLIPPER_FRONTEND_ORIGIN"):
    ORIGINS.append(os.environ["CLIPPER_FRONTEND_ORIGIN"])


@asynccontextmanager
async def lifespan(app):
    initialize()
    engine.start(os.getenv("CLIPPER_PUBLIC_URL","http://localhost:8000"))
    yield
    engine.pool.shutdown(wait=True)


app=FastAPI(title="ClipperMotion AI",lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=ORIGINS,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","[::1]","testserver"])
app.include_router(auth.router)
User=Depends(auth.current)


@app.middleware("http")
async def allow_studio_origins(req,call_next):
    origin=req.headers.get("origin")
    if origin and origin not in ORIGINS and origin!=str(req.base_url).rstrip("/"):
        return JSONResponse({"detail":"Unknown studio origin."},status_code=403)
    return await call_next(req)


@app.exception_handler(ValueError)
async def invalid(req,exc):
    return JSONResponse({"detail":str(exc)},status_code=422)


def own(kind,key,user):
    row=read(kind,key)
    if not row or row.get("owner")!=user["id"]:
        raise HTTPException(404,"Record not found.")
    return row


def public(row):
    return {k:v for k,v in row.items() if k not in ("owner","settings","snapshot","path")}


@app.get("/health")
def health():
    return {"ok":True,"localStudio":os.getenv("CLIPPER_LOCAL","1")=="1"}


@app.post("/api/projects/probe-url")
def probe(body:dict,user=User):
    return media.probe_url(str(body.get("url","")))


@app.post("/api/uploads")
def upload(file:UploadFile,user=User):
    ext=Path(file.filename or "").suffix.lower()
    if ext not in (".mp4",".mkv",".webm",".mov"):
        raise HTTPException(415,"Choose an MP4, MOV, MKV or WebM file.")
    key=uid()
    dest=ROOT/"uploads"/(key+ext)
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        with dest.open("xb") as out:
            while block:=file.file.read(1024*1024):
                out.write(block)
                if out.tell()>int(os.getenv("CLIPPER_MAX_UPLOAD_BYTES",str(16*1024**3))):
                    raise HTTPException(413,"Upload exceeds the configured size limit.")
        meta=media.inspect(dest)
        row=put("upload",key,dict(id=key,uploadId=key,owner=user["id"],path=str(dest),
                                  filename=Path(file.filename).name,sizeBytes=dest.stat().st_size,**meta))
        return public(row)
    except Exception:
        dest.unlink(missing_ok=True)
        raise


@app.post("/api/projects")
def create(settings:Settings,user=User,idempotency_key:str|None=Header(None)):
    data=settings.model_dump()
    if settings.uploadId:
        own("upload",settings.uploadId,user)
    elif settings.platform=="upload":
        raise HTTPException(422,"Upload a video before creating its project.")
    else:
        media.platform(settings.sourceUrl)
    with engine.gate:
        key=auth.digest(user["id"]+":"+idempotency_key) if idempotency_key else uid()
        old=read("project",key)
        if old:
            if old["settings"]!=data:
                raise HTTPException(409,"This request key was already used with different settings.")
            return {"project":public(old)}
        row={**data,"id":key,"owner":user["id"],"settings":data,"title":settings.title or "Source video",
             "channelName":"","thumbnailUrl":"","durationSec":0,"clips":[],"createdAt":engine.now(),
             "progressPercent":0,"status":"fetching","statusMessage":"Queued","renderedCount":0}
        put("project",key,row)
        engine.submit("project",key)
    return {"project":public(row)}


@app.get("/api/projects")
def projects(user=User):
    return {"projects":[public(p) for p in records("project") if p["owner"]==user["id"]]}


@app.get("/api/projects/{pid}")
def project(pid:str,user=User):
    return {"project":public(own("project",pid,user))}


@app.get("/api/projects/{pid}/events")
def events(pid:str,user=User):
    own("project",pid,user)
    async def updates():
        previous=None
        while True:
            row=read("project",pid)
            if not row:
                break
            current=json.dumps(dict(stage=row["status"],progress=row["progressPercent"],
                                    message=row["statusMessage"],project=public(row)))
            if current!=previous:
                yield "data: "+current+"\n\n"
                previous=current
            else:
                yield ": heartbeat\n\n"
            if row["status"] in ("completed","failed"):
                break
            await asyncio.sleep(1)
    return StreamingResponse(updates(),media_type="text/event-stream",headers={"Cache-Control":"no-cache"})


@app.post("/api/projects/{pid}/retry")
def retry(pid:str,user=User):
    with engine.gate:
        row=own("project",pid,user)
        if row["status"]=="failed":
            engine.project_stage(pid,"fetching",0,"Retrying from saved progress")
            engine.submit("project",pid)
    return project(pid,user)


@app.delete("/api/projects/{pid}")
def delete(pid:str,user=User):
    with engine.gate:
        own("project",pid,user)
        jobs=[j for j in records("export") if j["projectId"]==pid]
        if ("project",pid) in engine.active or any(("export",j["jobId"]) in engine.active for j in jobs):
            raise HTTPException(409,"Wait for the active render to finish.")
        remove("project",pid)
        for j in jobs:
            remove("export",j["jobId"])
        for kind in ("source","selection","activity"):
            remove(kind,pid)
        for s in records("speech"):
            if s["projectId"]==pid:
                remove("speech",s["id"])
        shutil.rmtree(engine.folder(pid),ignore_errors=True)
    return {"ok":True}


def find_clip(cid,user):
    pid=cid.split("-")[0]
    project=own("project",pid,user)
    for c in project["clips"]:
        if c["id"]==cid:
            return project,c
    raise HTTPException(404,"Clip not found.")


@app.get("/api/clips/{cid}")
def clip(cid:str,user=User):
    p,c=find_clip(cid,user)
    return {"project":public(p),"clip":c}


@app.get("/api/clips/{cid}/thumbnail")
def thumbnail(cid:str,user=User):
    p,c=find_clip(cid,user)
    return FileResponse(engine.folder(p["id"])/(c["id"]+".jpg"))


@app.patch("/api/clips/{cid}")
def patch_clip(cid:str,patch:Edit,user=User):
    p,_=find_clip(cid,user)
    if p["status"] not in ("completed","failed"):
        raise HTTPException(409,"Project is still rendering.")
    def apply(row):
        for i,c in enumerate(row["clips"]):
            if c["id"]==cid:
                try:
                    result=edited(c,patch,row["durationSec"])
                except (TypeError,KeyError,IndexError) as exc:
                    raise ValueError("Invalid clip edit fields.") from exc
                if result!=c:
                    result["revision"]=c["revision"]+1
                    result.pop("downloadUrl",None)
                row["clips"][i]=result
    modify("project",p["id"],apply)
    return {"clip":find_clip(cid,user)[1]}


@app.post("/api/clips/{cid}/export")
def queue_export(cid:str,body:Export,user=User):
    with engine.gate:
        p,c=find_clip(cid,user)
        try:
            snapshot=edited(c,body,p["durationSec"])
        except (TypeError,KeyError,IndexError) as exc:
            raise ValueError("Invalid export fields.") from exc
        j=engine.job_for(snapshot,user["id"],body.quality,body.aspectRatio,body.format)
        if j["status"]!="ready":
            engine.submit("export",j["jobId"])
        return public(j)


@app.get("/api/exports/{jid}")
def status(jid:str,user=User):
    return public(own("export",jid,user))


@app.get("/api/exports/{jid}/download")
def download(jid:str,inline:bool=False,user=User):
    j=own("export",jid,user)
    if j["status"]!="ready":
        raise HTTPException(409,"Export is still processing.")
    path=Path(j["path"])
    return FileResponse(path,filename=f"clip-{j['snapshot']['index']}-{j['quality']}{path.suffix}",
                        media_type="video/mp4" if path.suffix==".mp4" else "application/xml",
                        content_disposition_type="inline" if inline else "attachment")


@app.post("/api/clips/{cid}/broll/suggest")
def broll(cid:str,body:dict,user=User):
    _,c=find_clip(cid,user)
    start=max(0,min(float(body.get("timestampSec",0)),c["durationSec"]))
    terms=set(str(body.get("prompt","")).lower().split())
    uploads=[u for u in records("upload") if u["owner"]==user["id"]]
    uploads.sort(key=lambda u:sum(t in u["filename"].lower() for t in terms),reverse=True)
    return {"segments":[dict(id=uid(),assetId=u["id"],title=u["filename"],startSec=start,
                             endSec=min(start+3,c["durationSec"]),thumbnailUrl="",style="pip_top",source="uploaded")
                        for u in uploads[:1] if start<c["durationSec"]]}


def collection(kind,envelope):
    def listing(user=User):
        return {envelope:[public(v) for v in records(kind) if v["owner"]==user["id"]]}
    def save(body:dict,user=User):
        key=str(body.get("id") or uid())
        if len(key)>180:
            raise ValueError("Invalid item ID.")
        if kind=="calendar":
            find_clip(str(body.get("clipId","")),user)
            if body.get("status")=="published":
                raise ValueError("Calendar entries can be scheduled or drafted.")
        if kind=="templates":
            body["watermarkEnabled"]=False
        return public(put(kind,user["id"]+":"+key,{**body,"id":key,"owner":user["id"]}))
    app.add_api_route("/api/"+kind,listing,methods=["GET"],name="list_"+kind)
    app.add_api_route("/api/"+kind,save,methods=["POST"],name="save_"+kind)


for kind,envelope in [("templates","templates"),("calendar","posts"),("assets","assets")]:
    collection(kind,envelope)


@app.delete("/api/calendar/{post_id}")
def delete_post(post_id:str,user=User):
    if not remove("calendar",user["id"]+":"+post_id):
        raise HTTPException(404,"Post not found.")
    return {"ok":True}

