# ClipperMotion AI — Python Media Backend

100% watermark-free local FastAPI + FFmpeg + `faster-whisper` + OpenCV media backend for ClipperMotion AI, supporting up to **1080p** (`1080×1920`) and **2K QHD** (`1440×2560`) exports and Premiere/FCP FCPXML timelines.

## Storage & Workspace Layout
All runtime state, caches, uploads, media, and exports stay strictly inside `Z:\ClipperMotion Ai\backend`:
- SQLite database: `backend/data/studio.sqlite`
- Uploads: `backend/storage/uploads/`
- Project previews & thumbnails: `backend/storage/projects/`
- Final exported MP4 / FCPXML files: `backend/storage/exports/`
- Model & package caches: `backend/.cache/{uv,pip,hf,torch,pytest}`

## First-Time Setup (PowerShell)
```powershell
Set-Location "Z:\ClipperMotion Ai"
$uv = "C:\Users\ayush\.local\bin\uv.exe"
$py311 = "C:\Users\ayush\AppData\Roaming\uv\python\cpython-3.11.15-windows-x86_64-none\python.exe"
$env:UV_CACHE_DIR = "Z:\ClipperMotion Ai\backend\.cache\uv"
$env:TEMP = "Z:\ClipperMotion Ai\backend\tmp"
$env:TMP = "Z:\ClipperMotion Ai\backend\tmp"
& $uv venv "Z:\ClipperMotion Ai\backend\.venv" --python $py311 --seed
& $uv pip install --python "Z:\ClipperMotion Ai\backend\.venv\Scripts\python.exe" -r "Z:\ClipperMotion Ai\backend\requirements.txt"
```

## Daily One-Line Startup Command (Backend on `:8000`)
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "Z:\ClipperMotion Ai\backend\start.ps1"
```

## Frontend Connection
Start the Next.js studio in `Z:\ClipperMotion Ai` on port `3000`:
```powershell
npm run start -- -p 3000 -H 127.0.0.1
```
Then open `http://127.0.0.1:3000` (or `http://localhost:3000`). The studio polls `http://localhost:8000/health` automatically.

## Optional Environment Settings
Copy `backend/.env.example` and configure optional features:
- `CLIPPER_MODEL` (`tiny.en`, `base`, `small`): `faster-whisper` model size downloaded to `backend/.cache/hf`.
- `GOOGLE_CLIENT_ID`: enables strict Google ID token verification (`POST /api/auth/google`).
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`: enables live email OTP login (`POST /api/auth/email`).
- `CLIPPER_REQUIRE_AUTH=1`: enforces explicit Bearer/cookie sessions on all endpoints.
