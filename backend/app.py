"""FastAPI entry point (`backend.app:app`) wired to ClipperMotion AI frontend contract."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import analysis, auth, engine, media
from .models import CalendarPatch, Edit, Export, MarkerInput, RerankInput, Settings, edited
from .storage import initialize, modify, put, read, records, remove, storage_root, uid

ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
for env_key in ("CLIPPER_FRONTEND_ORIGIN", "CLIPPER_FRONTEND_ORIGINS"):
    raw_origins = os.getenv(env_key, "")
    for item in raw_origins.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned and cleaned not in ORIGINS:
            ORIGINS.append(cleaned)

ALLOW_VERCEL_REGEX = (
    r"https://.*\.vercel\.app"
    if os.getenv("CLIPPER_ALLOW_VERCEL_PREVIEWS", "1") == "1"
    else None
)
ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv(
        "CLIPPER_ALLOWED_HOSTS",
        "localhost,127.0.0.1,[::1],testserver,*.hf.space,*.onrender.com,*.koyeb.app,*",
    ).split(",")
    if h.strip()
]


@asynccontextmanager
async def lifespan(application: FastAPI):
    initialize()
    engine.start(os.getenv("CLIPPER_PUBLIC_URL", "http://localhost:8000"))
    yield
    engine.shutdown()


app = FastAPI(title="ClipperMotion AI Backend", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_origin_regex=ALLOW_VERCEL_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=ALLOWED_HOSTS,
)
app.include_router(auth.router)

User = Depends(auth.current)


@app.exception_handler(ValueError)
async def invalid_value(_req: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)}, status_code=422)


def _is_loopback_studio_user(user_id: str) -> bool:
    return os.environ.get("CLIPPER_REQUIRE_AUTH", "0") != "1" and os.environ.get(
        "CLIPPER_LOCAL", "1"
    ) == "1"


def own(kind: str, key: str, user: dict[str, Any]) -> dict[str, Any]:
    row = read(kind, key)
    if not row:
        raise HTTPException(404, "Record not found.")
    if row.get("owner") != user["id"] and not _is_loopback_studio_user(user["id"]):
        raise HTTPException(404, "Record not found.")
    return row


def public(row: dict[str, Any], base_url: str | None = None) -> dict[str, Any]:
    cleaned = {
        k: v
        for k, v in row.items()
        if k not in ("owner", "settings", "snapshot", "path")
    }
    if base_url and base_url != "http://localhost:8000":
        for url_key in ("thumbnailUrl", "videoUrl", "downloadUrl"):
            val = cleaned.get(url_key)
            if isinstance(val, str) and val.startswith("http://localhost:8000"):
                cleaned[url_key] = base_url + val.removeprefix("http://localhost:8000")
        if isinstance(cleaned.get("clips"), list):
            cleaned["clips"] = [public(c, base_url) for c in cleaned["clips"]]
    return cleaned


def _request_base_url(req: Request | None) -> str | None:
    env_pub = os.getenv("CLIPPER_PUBLIC_URL", "").strip().rstrip("/")
    if env_pub and env_pub != "http://localhost:8000":
        return env_pub
    if req is None:
        return None
    proto = req.headers.get("x-forwarded-proto") or req.url.scheme
    host = req.headers.get("x-forwarded-host") or req.headers.get("host")
    if host and "testserver" not in host:
        return f"{proto}://{host}".rstrip("/")
    return None


def _filtered_records(
    kind: str, user: dict[str, Any], base_url: str | None = None
) -> list[dict[str, Any]]:
    rows = records(kind)
    if _is_loopback_studio_user(user["id"]):
        return [public(r, base_url) for r in rows]
    return [public(r, base_url) for r in rows if r.get("owner") == user["id"]]


@app.get("/health")
def health():
    return {
        "ok": True,
        "localStudio": os.getenv("CLIPPER_LOCAL", "1") == "1",
        "watermark": False,
        "ffmpegReady": bool(media.FFMPEG),
    }


@app.post("/api/projects/probe-url")
@app.post("/api/media/probe-url")
def probe(body: dict[str, Any], _user=User):
    return media.probe_url(str(body.get("url", "")))


@app.post("/api/uploads")
def upload(file: UploadFile, user=User):
    raw_name = Path(file.filename or "upload.mp4").name
    ext = Path(raw_name).suffix.lower()
    if ext not in media.SUPPORTED_EXTENSIONS:
        raise HTTPException(415, "Upload an MP4, MOV, MKV, WebM, MP3, WAV, or M4A file.")

    key = uid()
    uploads_dir = storage_root() / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    raw_dest = uploads_dir / f"{key}{ext}"
    max_bytes = int(os.getenv("CLIPPER_MAX_UPLOAD_BYTES", str(8 * 1024**3)))

    try:
        with raw_dest.open("xb") as out:
            while chunk := file.file.read(1024 * 1024):
                out.write(chunk)
                if out.tell() > max_bytes:
                    raise HTTPException(413, "Upload exceeds size limit.")

        final_path = raw_dest
        if ext in media.AUDIO_ONLY_EXTENSIONS:
            mp4_dest = uploads_dir / f"{key}.mp4"
            media.normalize_audio_upload(raw_dest, mp4_dest)
            raw_dest.unlink(missing_ok=True)
            final_path = mp4_dest

        meta = media.inspect(final_path)
        row = put(
            "upload",
            key,
            {
                "id": key,
                "uploadId": key,
                "owner": user["id"],
                "path": str(final_path),
                "filename": raw_name,
                "sizeBytes": final_path.stat().st_size,
                **meta,
            },
        )
        return public(row)
    except Exception:
        raw_dest.unlink(missing_ok=True)
        raise


@app.post("/api/projects")
def create(
    settings: Settings,
    req: Request,
    user=User,
    idempotency_key: str | None = Header(None),
):
    data = settings.model_dump()
    if settings.uploadId:
        own("upload", settings.uploadId, user)
    elif settings.sourceUrl.strip():
        detected_plat = media.platform(settings.sourceUrl)
        if settings.platform == "upload":
            data["platform"] = detected_plat
    else:
        raise HTTPException(422, "Upload a video file before creating a local upload project.")

    base_url = _request_base_url(req)
    with engine.gate:
        key = auth.digest(f"{user['id']}:{idempotency_key}") if idempotency_key else uid()
        existing = read("project", key)
        if existing:
            if existing.get("settings") != data:
                raise HTTPException(409, "Idempotency key was already used with different settings.")
            return {"project": public(existing, base_url)}

        row = {
            **data,
            "id": key,
            "owner": user["id"],
            "settings": data,
            "title": settings.title or "Source video",
            "channelName": "",
            "thumbnailUrl": "",
            "durationSec": 0,
            "clips": [],
            "createdAt": engine.now(),
            "progressPercent": 4,
            "status": "fetching",
            "statusMessage": "Queued media ingestion...",
            "renderedCount": 0,
        }
        put("project", key, row)
        engine.submit("project", key)
    return {"project": public(row, _request_base_url(req))}


@app.get("/api/projects")
def list_projects(req: Request, user=User):
    return {"projects": _filtered_records("project", user, _request_base_url(req))}


@app.get("/api/projects/{pid}")
def get_project(pid: str, req: Request, user=User):
    return {"project": public(own("project", pid, user), _request_base_url(req))}


@app.get("/api/projects/{pid}/events")
def project_events(pid: str, req: Request, user=User):
    own("project", pid, user)
    base_url = _request_base_url(req)

    async def stream():
        previous = None
        while True:
            row = read("project", pid)
            if not row:
                break
            payload = json.dumps(
                {
                    "stage": row["status"],
                    "progress": row["progressPercent"],
                    "message": row["statusMessage"],
                    "project": public(row, base_url),
                }
            )
            if payload != previous:
                yield f"data: {payload}\n\n"
                previous = payload
            else:
                yield ": heartbeat\n\n"
            if row["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/projects/{pid}/retry")
def retry_project(pid: str, req: Request, user=User):
    with engine.gate:
        row = own("project", pid, user)
        if row["status"] == "failed":
            engine.project_stage(pid, "fetching", 5, "Retrying from saved checkpoints")
            engine.submit("project", pid)
    return get_project(pid, req, user)


@app.get("/api/projects/{pid}/moments")
def search_project_moments(pid: str, q: str = "", user=User):
    row = own("project", pid, user)
    return {"moments": analysis.search_moments(row.get("clips", []), q)}


@app.post("/api/projects/{pid}/markers")
def add_creator_marker(pid: str, marker: MarkerInput, user=User):
    row = own("project", pid, user)
    item = {"id": uid(), **marker.model_dump(), "createdAt": engine.now()}
    modify("project", pid, lambda p: p.setdefault("markers", []).append(item))
    return {"marker": item, "markers": read("project", pid)["markers"]}


@app.post("/api/projects/{pid}/rerank")
def rerank_project_highlights(pid: str, req: Request, body: RerankInput, user=User):
    own("project", pid, user)
    clips = engine.rerank_project(
        pid,
        body.prompt,
        {
            "speechWeight": body.speechWeight,
            "audioWeight": body.audioWeight,
            "motionWeight": body.motionWeight,
            "keywordWeight": body.keywordWeight,
        },
    )
    base_url = _request_base_url(req)
    return {"clips": [public(c, base_url) for c in clips]}


@app.delete("/api/projects/{pid}")
def delete_project(pid: str, user=User):
    with engine.gate:
        own("project", pid, user)
        jobs = [j for j in records("export") if j.get("projectId") == pid]
        if ("project", pid) in engine.active or any(
            ("export", j["jobId"]) in engine.active for j in jobs
        ):
            raise HTTPException(409, "Wait for active render tasks to finish.")
        remove("project", pid)
        for j in jobs:
            exp_path = j.get("path")
            if exp_path and Path(exp_path).is_file():
                Path(exp_path).unlink(missing_ok=True)
            remove("export", j["jobId"])
        for kind in ("source", "selection", "activity"):
            remove(kind, pid)
        for s in records("speech"):
            if s.get("projectId") == pid:
                remove("speech", s["id"])
        shutil.rmtree(engine.folder(pid), ignore_errors=True)
    return {"ok": True}


def find_clip(cid: str, user: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    pid = cid.split("-")[0]
    project_row = read("project", pid)
    if project_row and (
        project_row.get("owner") == user["id"] or _is_loopback_studio_user(user["id"])
    ):
        for c in project_row.get("clips", []):
            if c["id"] == cid:
                return project_row, c
    for project_row in records("project"):
        if project_row.get("owner") != user["id"] and not _is_loopback_studio_user(user["id"]):
            continue
        for c in project_row.get("clips", []):
            if c["id"] == cid:
                return project_row, c
    raise HTTPException(404, "Clip not found.")


@app.get("/api/clips/{cid}")
def get_clip(cid: str, req: Request, user=User):
    p, c = find_clip(cid, user)
    base_url = _request_base_url(req)
    return {"project": public(p, base_url), "clip": public(c, base_url)}


@app.get("/api/clips/{cid}/thumbnail")
def clip_thumbnail(cid: str, user=User):
    p, c = find_clip(cid, user)
    thumb = engine.folder(p["id"]) / f"{c['id']}.jpg"
    if not thumb.is_file():
        src = engine.source(p["id"])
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
                thumb,
            ],
            timeout=60,
        )
    return FileResponse(thumb, media_type="image/jpeg")


@app.get("/api/clips/{cid}/stream")
def clip_stream(cid: str, user=User):
    p, c = find_clip(cid, user)
    stream_rec = read("clip_stream", c["id"])
    if stream_rec:
        job = read("export", stream_rec["jobId"])
        if job and job.get("status") == "ready" and job.get("path") and Path(job["path"]).is_file():
            return FileResponse(
                Path(job["path"]),
                media_type="video/mp4",
                filename=f"{c['id']}.mp4",
                content_disposition_type="inline",
            )
    job = engine.job_for(c, p["owner"], c.get("exportQuality", "1080p"), c["layout"]["aspectRatio"], "mp4")
    engine.export(job["jobId"])
    put("clip_stream", c["id"], {"jobId": job["jobId"]})
    fresh = read("export", job["jobId"])
    if fresh and fresh.get("status") == "ready" and fresh.get("path") and Path(fresh["path"]).is_file():
        return FileResponse(
            Path(fresh["path"]),
            media_type="video/mp4",
            filename=f"{c['id']}.mp4",
            content_disposition_type="inline",
        )
    raise HTTPException(404, "Preview stream is still rendering.")


@app.patch("/api/clips/{cid}")
def patch_clip(cid: str, patch: Edit, req: Request, user=User):
    p, _ = find_clip(cid, user)
    if p["status"] not in ("completed", "failed"):
        raise HTTPException(409, "Project is still rendering.")

    def apply(row: dict[str, Any]) -> None:
        for i, c in enumerate(row["clips"]):
            if c["id"] == cid:
                try:
                    result = edited(c, patch, float(row["durationSec"]))
                except (TypeError, KeyError, IndexError) as exc:
                    raise ValueError("Invalid clip edit fields.") from exc
                if result != c:
                    result["revision"] = int(c.get("revision", 1)) + 1
                    result.pop("downloadUrl", None)
                row["clips"][i] = result
                return

    modify("project", p["id"], apply)
    return {"clip": public(find_clip(cid, user)[1], _request_base_url(req))}


@app.post("/api/clips/{cid}/variants")
def create_clip_variant(cid: str, body: dict[str, Any], req: Request, user=User):
    p, c = find_clip(cid, user)
    ratio = str(body.get("aspectRatio") or ("1:1" if c["layout"]["aspectRatio"] == "9:16" else "9:16"))
    mode = str(body.get("layoutMode") or c["layout"]["mode"])
    preset_id = str(body.get("captionPresetId") or c["captionStyle"]["presetId"])
    variant = {
        **c,
        "id": f"{p['id']}-v{uid()[:6]}",
        "index": len(p["clips"]) + 1,
        "title": f"{c['title']} ({ratio} Variant)",
        "layout": {**c["layout"], "aspectRatio": ratio, "mode": mode},
        "captionStyle": engine.PRESETS.get(preset_id, c["captionStyle"]),
        "watermark": False,
        "revision": 1,
        "createdAt": engine.now(),
    }
    variant.pop("videoUrl", None)
    variant.pop("downloadUrl", None)
    modify("project", p["id"], lambda row: row["clips"].append(variant))
    return {"clip": public(variant, _request_base_url(req))}


@app.post("/api/clips/{cid}/export")
def queue_export(cid: str, body: Export, req: Request, user=User):
    with engine.gate:
        p, c = find_clip(cid, user)
        try:
            snapshot = edited(c, body, float(p["durationSec"]))
        except (TypeError, KeyError, IndexError) as exc:
            raise ValueError("Invalid export fields.") from exc
        j = engine.job_for(snapshot, user["id"], body.quality, body.aspectRatio, body.format)
        if j["status"] != "ready" or not j.get("path") or not Path(j["path"]).is_file():
            engine.submit("export", j["jobId"])
        return public(j, _request_base_url(req))


@app.get("/api/exports/{jid}")
def export_status(jid: str, req: Request, user=User):
    return public(own("export", jid, user), _request_base_url(req))


@app.get("/api/exports/{jid}/download")
def download_export(jid: str, inline: bool = False, user=User):
    j = own("export", jid, user)
    if j["status"] != "ready" or not j.get("path"):
        raise HTTPException(409, "Export is still rendering.")
    path = Path(j["path"])
    if not path.is_file():
        raise HTTPException(404, "Export artifact is missing.")
    ext = path.suffix.lower()
    idx = j.get("snapshot", {}).get("index", 1)
    fname = f"ClipperMotion-clip-{idx}-{j['quality']}{ext}"
    return FileResponse(
        path,
        filename=fname,
        media_type="video/mp4" if ext == ".mp4" else "application/xml",
        content_disposition_type="inline" if inline else "attachment",
    )


@app.post("/api/clips/{cid}/broll/suggest")
def broll_suggest(cid: str, body: dict[str, Any], user=User):
    p, c = find_clip(cid, user)
    start = max(0.0, min(float(body.get("timestampSec", 0.0)), max(0.5, float(c["durationSec"]) - 1.0)))
    end = round(min(float(c["durationSec"]), start + 2.6), 3)
    prompt_txt = str(body.get("prompt") or c.get("title") or "B-Roll Overlay").strip()
    terms = set(prompt_txt.lower().split())
    uploads = [
        u
        for u in records("upload")
        if u.get("owner") == user["id"] or _is_loopback_studio_user(user["id"])
    ]
    uploads.sort(key=lambda u: sum(t in u["filename"].lower() for t in terms), reverse=True)
    segments = [
        {
            "id": uid(),
            "assetId": uploads[0]["id"] if uploads else None,
            "title": uploads[0]["filename"] if uploads else f"AI B-Roll: {prompt_txt[:36]}",
            "startSec": round(start, 3),
            "endSec": end,
            "thumbnailUrl": c.get("thumbnailUrl") or p.get("thumbnailUrl") or "",
            "style": "pip_top",
            "source": "uploaded" if uploads else "ai_stock",
        }
    ]
    return {"segments": segments}


@app.get("/api/templates")
def list_templates(user=User):
    return {"templates": _filtered_records("templates", user)}


@app.post("/api/templates")
def create_template(body: dict[str, Any], user=User):
    key = str(body.get("id") or uid())
    row = {**body, "id": key, "owner": user["id"], "watermarkEnabled": False}
    return public(put("templates", f"{user['id']}:{key}", row))


@app.delete("/api/templates/{tpl_id}")
def delete_template(tpl_id: str, user=User):
    if remove("templates", f"{user['id']}:{tpl_id}"):
        return {"ok": True}
    if _is_loopback_studio_user(user["id"]):
        for row in records("templates"):
            if row.get("id") == tpl_id and remove("templates", f"{row.get('owner')}:{tpl_id}"):
                return {"ok": True}
    raise HTTPException(404, "Template not found.")


@app.get("/api/calendar")
def list_calendar(user=User):
    return {"posts": _filtered_records("calendar", user)}


@app.post("/api/calendar")
def create_calendar_post(body: dict[str, Any], user=User):
    key = str(body.get("id") or uid())
    if body.get("clipId"):
        find_clip(str(body["clipId"]), user)
    row = {**body, "id": key, "owner": user["id"]}
    put("calendar", f"{user['id']}:{key}", row)
    return {"posts": _filtered_records("calendar", user), "post": public(row)}


@app.patch("/api/calendar/{post_id}")
def patch_calendar_post(post_id: str, patch: CalendarPatch, user=User):
    changes = patch.model_dump(exclude_unset=True)
    target_key = f"{user['id']}:{post_id}"
    if not read("calendar", target_key) and _is_loopback_studio_user(user["id"]):
        for row in records("calendar"):
            if row.get("id") == post_id:
                target_key = f"{row.get('owner')}:{post_id}"
                break
    if not read("calendar", target_key):
        raise HTTPException(404, "Scheduled post not found.")
    updated = modify("calendar", target_key, lambda row: row.update(changes))
    return {"post": public(updated), "posts": _filtered_records("calendar", user)}


@app.delete("/api/calendar/{post_id}")
def delete_calendar_post(post_id: str, user=User):
    if remove("calendar", f"{user['id']}:{post_id}"):
        return {"ok": True}
    if _is_loopback_studio_user(user["id"]):
        for row in records("calendar"):
            if row.get("id") == post_id and remove("calendar", f"{row.get('owner')}:{post_id}"):
                return {"ok": True}
    raise HTTPException(404, "Scheduled post not found.")


@app.get("/api/assets")
def list_assets(user=User):
    return {"assets": _filtered_records("assets", user)}


@app.post("/api/assets")
def create_asset(body: dict[str, Any], user=User):
    key = str(body.get("id") or uid())
    row = {**body, "id": key, "owner": user["id"]}
    return public(put("assets", f"{user['id']}:{key}", row))


@app.delete("/api/assets/{asset_id}")
def delete_asset(asset_id: str, user=User):
    if remove("assets", f"{user['id']}:{asset_id}"):
        return {"ok": True}
    if _is_loopback_studio_user(user["id"]):
        for row in records("assets"):
            if row.get("id") == asset_id and remove("assets", f"{row.get('owner')}:{asset_id}"):
                return {"ok": True}
    raise HTTPException(404, "Asset not found.")


@app.get("/api/auth/cookies/status")
def cookie_status():
    configured = media.cookies_path() is not None
    return {"configured": configured}


@app.post("/api/auth/cookies")
async def upload_cookies(file: UploadFile, user=User):
    content = await file.read()
    text = content.decode("utf-8", errors="replace")
    if len(content) > 2 * 1024 * 1024 or not content.strip():
        raise HTTPException(400, "Provide a non-empty Netscape cookies.txt file under 2 MB.")
    if "youtube" not in text.lower() and "# netscape" not in text.lower() and "\t" not in text:
        raise HTTPException(400, "File does not look like a Netscape cookies.txt export.")
    target = media.data_root() / "youtube_cookies.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return {"configured": True}


@app.delete("/api/auth/cookies")
def clear_cookies(user=User):
    target = media.data_root() / "youtube_cookies.txt"
    existed = target.is_file()
    target.unlink(missing_ok=True)
    return {"configured": media.cookies_path() is not None, "removed": existed}
