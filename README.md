<div align="center">

<img src="docs/assets/hero-banner.svg" alt="ClipperMotion AI Hero Banner" width="100%" />

<br/>
<br/>

**Turn any long YouTube video, live stream, Twitch, or Kick broadcast into 10–15 viral vertical shorts — completely free, forever, with ZERO watermarks.**

<br/>

[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e?style=for-the-badge)](./LICENSE)
[![Free Forever](https://img.shields.io/badge/Watermark-0%20Watermark-16a34a?style=for-the-badge)](#why-clippermotion-ai)
[![Export Quality](https://img.shields.io/badge/Export-1080p%20%2F%202K%20QHD-7c3aed?style=for-the-badge)](#pro-clip-studio)
[![Next.js 16](https://img.shields.io/badge/Next.js-16.4-000000?style=for-the-badge&logo=next.js&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?style=for-the-badge&logo=fastapi&logoColor=white)](./backend/app.py)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](./backend/requirements.txt)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-H.264%20%2F%20ASS-007808?style=for-the-badge&logo=ffmpeg&logoColor=white)](./backend/render.py)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind%20CSS-4.3-06b6d4?style=for-the-badge&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

<br/>

[Overview](#-why-clippermotion-ai) •
[Workflow Pipeline](#-how-it-works-5-stage-pipeline) •
[Architecture](#️-system-architecture) •
[Pages & Features](#-studio-routes--features) •
[Quick Start](#-quick-start-in-60-seconds) •
[Backend Architecture & API](#-backend-architecture--api-http-localhost8000) •
[Free Deployment](./DEPLOY_FREE.md) •
[Contributing](#-contributing)

</div>

---

## ✨ Why ClipperMotion AI?

Creators spend hours scrubbing 3-to-4-hour livestreams and podcasts to manually cut vertical clips — or pay steep monthly fees to remove watermarks and unlock 1080p / 2K exports.

**ClipperMotion AI** unifies the strongest creator workflows from three industry tools into one fast, open, dark-first studio workspace:

| Capability | Inspired By | What ClipperMotion AI Gives You (100% Free) |
| :--- | :--- | :--- |
| **1-Click Viral Clipping & 0–99 Scoring** | **OpusClip** | Paste any link and extract **10–15 unique reels** scored across **Hook, Flow, Engagement & Trend Fit** |
| **Clean 9:16 Auto-Reframe & Voice Focus** | **2short.ai** | Active speaker tracking, silence trimming, filler removal & multi-aspect presets (`9:16`, `1:1`, `4:5`, `16:9`) |
| **Dual-Screen Facecam + Gameplay Split** | **StreamLadder** | Adjustable top facecam split height (`25%–55%`) + bottom gameplay canvas built for Twitch, Kick & YT Live |
| **Zero-Watermark HD / 2K Output** | **Open Creator Standard** | **No paywall, no credit expiry, no watermark (`watermark: false`)** across 1080p HD & 2K QHD exports |

> [!NOTE]
> **Works Out of the Box Even Offline:** Built-in **Studio Preview Mode** activates automatically if no local media backend is running on `:8000`, so anyone can test the full UI, URL probing, 10–15 reel generation, caption editor, and timeline right away. When your backend starts on `:8000`, the header badge switches to **Engine Connected** automatically.

---

## 🚀 How It Works (5-Stage Pipeline)

<div align="center">
  <img src="docs/assets/pipeline-flow.svg" alt="ClipperMotion AI 5-Stage Stream-to-Reels Pipeline" width="100%" />
</div>

1. **Drop Link or Upload Video**: Supports **YouTube, YouTube Live, Twitch, Kick, Rumble, Vimeo, Zoom, Google Drive, Loom, Riverside, StreamYard, Facebook, X/Twitter, LinkedIn**, and local files (`MP4`, `MOV`, `MKV`, `WebM`).
2. **Choose AI Preset & Reel Count (`10–15`)**: Pick `ClipAnything`, `Podcasts`, or `StreamGPT` (`Stream Highlights`), target length, language, `Auto-Reframe` vs `Dual-Cam Split`, caption theme, and `10`, `12`, or `15` clips per video.
3. **Word-Synced Transcription & Virality Scoring**: Ranks every cut `0–99` with individual sub-scores (`Hook`, `Flow`, `Engagement`, `Trend Fit`) and explains *why* the clip works.
4. **Customize in Pro Clip Studio**: Edit individual transcript words, switch kinetic caption presets (`Mozi`, `Beasty`, `Karaoke`, `Pod P`, `Think Media`, `Simple`, `Popline`), insert AI B-Roll cutaways, add 3-second viral hook banners, toggle silence cut & profanity bleep.
5. **Export Free in 1080p / 2K or Schedule**: Render clean MP4 without any watermark, or schedule posts directly to YouTube Shorts, Instagram Reels, and TikTok.

---

## 🏗️ System Architecture

<div align="center">
  <img src="docs/assets/architecture-diagram.svg" alt="ClipperMotion AI End-to-End Architecture Block Diagram" width="100%" />
</div>

### Live Data & SSE Processing Flow

```mermaid
sequenceDiagram
    actor Creator
    participant UI as Next.js 16 Studio (:3000)
    participant API as clip-api.ts / StudioProvider
    participant BE as Media Backend (:8000)

    Creator->>UI: Paste YouTube / Twitch / Kick link
    UI->>API: probeSourceUrl(url)
    alt Backend Online (GET /health == 200)
        API->>BE: POST /api/projects/probe-url
        BE-->>UI: Title, duration, thumbnail, stream flag
        Creator->>UI: Click "Get free clips" (10-15 reels)
        API->>BE: POST /api/projects (targetClipCount: 12)
        BE-->>UI: Stream SSE progress (/api/projects/:id/events)
        BE-->>UI: Completed Project with 10-15 Clips + Download URLs
    else Backend Offline (Studio Preview Mode)
        API-->>UI: Instant platform detection + thumbnail preview
        API-->>UI: Generate 10-15 unique preview clips locally
        UI-->>Creator: Open interactive Timeline & Pro Clip Studio
    end
```

### Frontend State & Route Architecture

```mermaid
flowchart LR
    A["SignInGate (/login, /)"] --> B["HomeDashboard (/dashboard)"]
    B -->|"URL Probe & 10-15 Clips"| C["Projects View (/projects)"]
    C --> D["ProjectDetailsView (/projects/[id])"]
    D -->|"Virality Timeline & Cards"| E["ProClipStudio (/editor/[clipId])"]
    E --> F["Captions Studio (/captions)"]
    E --> G["Brand Templates (/templates)"]
    E --> H["Social Calendar (/calendar)"]
    E --> I["Asset Library (/assets)"]
    D --> J["Analytics (/analytics)"]
```

---

## 🧩 Studio Routes & Features

| Route | Component / Module | Capabilities |
| :--- | :--- | :--- |
| `/` & `/login` | [`SignInGate`](./src/components/SignInGate.tsx) | Blurred glass OAuth gate (`Google`, `Apple`, `Twitch`, `Kick`, `Email`, `Facebook`) |
| `/dashboard` | [`HomeDashboard`](./src/components/HomeDashboard.tsx) | Pill link drop-box, file uploader, live metadata probe, AI Settings (`10 / 12 / 15` reels, `2K QHD`), 5-stage progress tracker |
| `/projects` & `/projects/[id]` | [`ProjectDetailsView`](./src/components/ProjectDetailsView.tsx) | Interactive **Source Stream Engagement Timeline**, Grid/List switcher, score sorting, 4-metric Virality Breakdown |
| `/editor/[clipId]` | [`ProClipStudio`](./src/components/ProClipStudio.tsx) | Multi-track player (`Auto-Reframe` + `Dual-Cam Split`), inline word editor, B-Roll cutaways, 3s AI Hook banner, Audio cleanup, 2K Export modal |
| `/captions` | [`Captions Studio`](./src/app/captions/page.tsx) | Standalone subtitle lab with 7 kinetic creator styles (`Mozi`, `Beasty`, `Karaoke`, `Pod P`, `Think Media`, `Simple`, `Popline`) |
| `/templates` | [`Brand Templates`](./src/app/templates/page.tsx) | Reusable dual-screen facecam heights + caption palettes (`watermarkEnabled: false` locked) |
| `/calendar` | [`Social Calendar`](./src/app/calendar/page.tsx) | Queue and manage scheduled YouTube Shorts, Instagram Reels, and TikTok posts |
| `/assets` | [`Asset Library`](./src/app/assets/page.tsx) | Source VODs, AI B-Roll clips, royalty-free audio tracks, and reaction emotes |
| `/analytics` | [`Analytics`](./src/app/analytics/page.tsx) | Track total shorts, average Virality Score, average 3s Hook strength, and top-performing clips |

---

## 🛠️ Engineering Decisions & Full-Stack Architecture

| Layer | Choice | Engineering Rationale |
| :--- | :--- | :--- |
| **Frontend Framework** | **Next.js 16.4 (App Router + Turbopack)** | Instant SSR/hydration, dynamic routes (`/projects/[id]`, `/editor/[clipId]`), fast incremental rebuilds |
| **Styling & Motion** | **Tailwind CSS v4 + Framer Motion 12** | Zero-runtime utilities mapped to dark `#09090b` design tokens, glass blur surfaces & animated drawers |
| **Backend API Server** | **FastAPI 0.165 + Uvicorn (`backend.app:app`)** | Async SSE pipeline streaming, range-capable MP4 video streaming, SHA-256 cached export queue |
| **Speech & Vision AI** | **`faster-whisper` (`int8`) + OpenCV Haar Tracking** | Word-level transcription cached locally (`backend/.cache/hf`), speaker-centered crops & kinetic `.ass` subtitles |
| **Video Engine** | **FFmpeg (`imageio-ffmpeg` / `libx264` + `aac`) + `yt-dlp`** | Exact `1080p` (`1080×1920`) & `2K QHD` (`1440×2560`) MP4 + `FCPXML v1.9` timelines with **0 watermarks** |
| **Persistence** | **SQLite WAL (`backend/data/studio.sqlite`)** | Checkpointed transcription/activity state enabling safe restarts, retries, explainable reranks & edit variants |
| **Verification & CI** | **Pytest + TypeScript 5 + Vitest 3 + ESLint 9 + GitHub CI** | Full backend E2E FFmpeg decode verification (`6/6`) alongside strict UI typecheck, unit tests & production build |

---

## ⚡ Quick Start in 60 Seconds

### Prerequisites
- **Node.js** `20+` (`pnpm` or `npm`)
- **Python** `3.11+` (`uv` or `pip` — FFmpeg binary installs automatically via `imageio-ffmpeg`)

### 1. Clone & Install Frontend + Backend
```bash
git clone https://github.com/Ayushnot41/ClipperMotion-AI.git
cd ClipperMotion-AI
pnpm install --no-frozen-lockfile

# Install isolated Python 3.11 backend into backend/.venv
python -m venv backend/.venv
# Windows: backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
# macOS/Linux: backend/.venv/bin/pip install -r backend/requirements.txt
```

### 2. Run Both Servers (Windows 1-Command Launcher)
```powershell
# Automatically clears stale listeners on :8000 / :3000 and starts Full-Stack Studio
powershell -NoProfile -ExecutionPolicy Bypass -File ".\start-studio.ps1"
```
Or start each service individually:
```powershell
# Terminal 1 — Media Engine (:8000, auto-frees port conflicts)
powershell -NoProfile -ExecutionPolicy Bypass -File ".\backend\start.ps1"

# Terminal 2 — Next.js Studio UI (:3000)
pnpm build && pnpm start
```
Open **[http://localhost:3000](http://localhost:3000)** in your browser (**Engine Connected** activates automatically once `http://localhost:8000/health` returns `200`).

### ☁️ Deploy Online for \$0/Month (Free Forever)
See the complete step-by-step cloud guide in **[DEPLOY_FREE.md](./DEPLOY_FREE.md)** using **Hugging Face Spaces Docker (Free 16 GB RAM)** for [backend/Dockerfile](./backend/Dockerfile) + **Vercel Hobby (Free)** for Next.js (or [render.yaml](./render.yaml) on Render Blueprints).

---

## 🔌 Backend Architecture & API (`http://localhost:8000`)

The production backend lives cleanly inside [`backend/`](./backend/README.md) with project-local storage (`backend/data/`, `backend/storage/`, `backend/.cache/`) and implements every capability in [API_CONTRACT.md](./API_CONTRACT.md):

<details>
<summary><strong>View Full Implemented Backend Endpoint Map</strong></summary>

1. **Health & CORS**
   - `GET /health` -> HTTP `200` `{ "ok": true, "localStudio": true, "watermark": false, "ffmpegReady": true }`
   - Multi-origin CORS for `localhost:3000`, `127.0.0.1:3000`, `CLIPPER_FRONTEND_ORIGINS`, and `https://*.vercel.app`
2. **Authentication**
   - `POST /api/auth/google`, `POST /api/auth/email`, `POST /api/auth/login`, `POST /api/auth/local`, `POST /api/auth/logout`, `GET /api/auth/me`
   - Distinguishes verified OAuth/SMTP sessions (`GOOGLE_CLIENT_ID` / `SMTP_HOST`) from seamless loopback local studio logins
3. **16-Platform Ingest, Audio Normalization & 10–15 Reel Extraction**
   - `POST /api/projects/probe-url` (alias `/api/media/probe-url`) — `yt-dlp` probe with offline fallback metadata
   - `POST /api/uploads` — multipart ingest for `MP4`, `MOV`, `MKV`, `WebM`, plus automatic waveform visual MP4 conversion for `MP3`, `WAV`, `M4A`
   - `POST /api/projects` — clamps `targetClipCount` to `10–15` (default `12`), generates disjoint non-overlapping highlights using `faster-whisper` + FFmpeg motion/audio peaks + creator markers, detects cross-project duplicates, and reports honest `shortfallReason` on short footage
   - `GET /api/projects/:id/events` — real-time **SSE** pipeline stage updates (`fetching` -> `transcribing` -> `analyzing` -> `reframing` -> `completed`)
   - `POST /api/projects/:id/retry` — resumes failed/interrupted projects from saved SQLite activity/speech checkpoints
4. **Moment Search, Explainable Reranking & Pro Clip Studio**
   - `GET /api/projects/:id/moments?q=...` — search spoken transcript words & hooks across clips
   - `POST /api/projects/:id/markers` & `POST /api/projects/:id/rerank` — creator markers + prompt/signal reranking (`motion`, `audio`, `speech`, `keyword`)
   - `GET/PATCH /api/clips/:clipId` — trim edits with transcript word rebasing, captions (`captions.json`), protected gameplay HUD region (`protectedRegion`), StreamLadder `camBox` + `splitRatioPercent`, audio filters
   - `GET /api/clips/:clipId/stream` & `/thumbnail` — byte-range MP4 preview streaming + extracted clip frame thumbnails
   - `POST /api/clips/:clipId/variants` & `POST /api/clips/:clipId/broll/suggest` — 1-click multi-ratio variants (`9:16`, `1:1`, `4:5`, `16:9`) & contextual B-roll suggestions
5. **Zero-Watermark 1080p / 2K / FCPXML Export Pipeline**
   - `POST /api/clips/:clipId/export`, `GET /api/exports/:jobId`, `GET /api/exports/:jobId/download` — async SHA-256 cached H.264/AAC MP4 exports (`1080×1920`, `1440×2560`, `1080×1080`, `1080×1350`, `1920×1080`, `watermark: false`) & Premiere/Final Cut `FCPXML v1.9` timelines
6. **Templates, Calendar & Assets CRUD**
   - `GET` / `POST` / `DELETE` `/api/templates`
   - `GET` / `POST` / `PATCH` / `DELETE` `/api/calendar` (`{ "posts": [...] }`)
   - `GET` / `POST` / `DELETE` `/api/assets`

</details>

### Current Full-Stack Component Status

| Layer | Status | Details |
| :--- | :--- | :--- |
| **Next.js 16 Frontend & Studio UI** | ✅ **Complete & Verified** | Passes `tsc --noEmit`, `vitest`, `eslint` (0 errors), `next build` (12 routes) & browser E2E playback |
| **REST + SSE Integration Client** | ✅ **Complete & Verified** | Live sync + SSE-to-polling fallback + error recovery card + offline Studio Preview Mode |
| **FastAPI + FFmpeg + Whisper Backend** | ✅ **Complete & Verified** | Passes `pytest` (`6/6` incl. real `1080p`/`2K` FFmpeg EOF decode & `FCPXML`), Dockerized for free cloud deploy |

---

## 🧪 Verification & Quality Checks

Run the complete local full-stack verification suite:

```bash
# 1. Backend integration & FFmpeg/OpenCV pipeline tests
backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# 2. Strict TypeScript check
npx tsc --noEmit

# 3. Frontend unit tests (Platform parser, zero-watermark invariants, 10-15 reel generation)
npx vitest run

# 4. ESLint check
npm run lint

# 5. Full production Next.js + Turbopack CSS build
npm run build
```

Both Frontend and Backend checks run automatically on every push and pull request via [GitHub Actions CI](./.github/workflows/ci.yml).

---

## 📂 Project Structure

```text
ClipperMotion-AI/
├── .github/
│   ├── ISSUE_TEMPLATE/         # Bug report & feature request templates
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml        # Automated Frontend + Python Backend CI
├── backend/                    # Production FastAPI + FFmpeg + Whisper + OpenCV engine
│   ├── app.py                  # FastAPI REST, SSE, upload, stream & export routes
│   ├── auth.py                 # Loopback + OAuth/SMTP studio sessions
│   ├── analysis.py             # faster-whisper transcription, peak ranking, search & dedupe
│   ├── engine.py               # Checkpointed async worker pool, variants & reranking
│   ├── media.py                # imageio-ffmpeg / PyAV inspection, audio normalization & yt-dlp
│   ├── models.py               # Pydantic schemas, trim rebasing & validation
│   ├── render.py               # 1080p/2K H.264/AAC MP4 + ASS subtitles + face tracking + FCPXML
│   ├── storage.py              # Project-local SQLite WAL persistence (backend/data & storage)
│   ├── captions.json           # Kinetic caption presets (Mozi, Beasty, Karaoke, etc.)
│   ├── tests/test_backend.py   # Automated pytest integration & media decode suite
│   ├── Dockerfile              # Cloud Docker image for Hugging Face Spaces / Render / Koyeb
│   ├── start.ps1               # Windows launcher with auto port-conflict resolution
│   ├── BUILD_DONE.md           # Verified media specs & E2E playback proof record
│   └── requirements.txt
├── docs/assets/                # Custom animated SVG banner & block diagrams
├── src/
│   ├── app/                    # Next.js 16 App Router pages (12 routes)
│   │   ├── dashboard/          # Main studio drop-box & projects home
│   │   ├── projects/[id]/      # Stream timeline, search, AI rerank & 10-15 clip cards
│   │   ├── editor/[clipId]/    # Multi-track Pro Clip Studio & FCPXML/MP4 Export
│   │   ├── captions/           # Kinetic captions preset studio
│   │   ├── templates/          # Brand & dual-screen presets
│   │   ├── calendar/           # Social scheduling queue
│   │   ├── assets/             # B-Roll, audio & emote library
│   │   ├── analytics/          # Virality & retention metrics
│   │   └── login/              # OAuth gate
│   ├── components/             # BrandMark (C+M), HomeDashboard, ProClipStudio, etc.
│   ├── lib/                    # API client, platform parser, presets, StudioProvider
│   └── types/                  # Strict TypeScript interfaces
├── API_CONTRACT.md             # Full backend REST & SSE specification
├── DEPLOY_FREE.md              # Step-by-step $0 free Vercel + Hugging Face deployment guide
├── render.yaml                 # Render Blueprint Docker service definition
├── start-studio.ps1            # 1-command full-stack Windows launcher (:8000 + :3000)
├── .env.example                # Safe environment variable template
└── package.json
```

---

## 🤝 Contributing

Contributions are welcome! Whether it's new caption animations, additional platform URL parsers, FFmpeg filter pipelines, or backend adapters matching `API_CONTRACT.md`:

1. Read [CONTRIBUTING.md](./CONTRIBUTING.md)
2. Fork the repository & create your feature branch (`git checkout -b feat/amazing-feature`)
3. Commit your changes using Conventional Commits (`git commit -m "feat: add amazing feature"`)
4. Open a Pull Request!

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](./LICENSE) for details.

<div align="center">

**If ClipperMotion AI helps your channel grow, please consider giving this repo a ⭐ Star!**

</div>
