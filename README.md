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
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178c6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS v4](https://img.shields.io/badge/Tailwind%20CSS-4.3-06b6d4?style=for-the-badge&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

<br/>

[Overview](#-why-clippermotion-ai) •
[Workflow Pipeline](#-how-it-works-5-stage-pipeline) •
[Architecture](#️-system-architecture) •
[Pages & Features](#-studio-routes--features) •
[Quick Start](#-quick-start-in-60-seconds) •
[Backend API Contract](#-backend-api-contract-http-localhost8000) •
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

## 🛠️ Engineering Decisions & Tech Stack

| Layer | Choice | Engineering Rationale |
| :--- | :--- | :--- |
| **Framework** | **Next.js 16.4 (App Router + Turbopack)** | Instant SSR/hydration, dynamic routes (`/projects/[id]`, `/editor/[clipId]`), fast incremental rebuilds |
| **Styling** | **Tailwind CSS v4 (`@tailwindcss/turbopack`)** | Zero-runtime CSS utilities mapped to dark `#09090b` design tokens & glass blur surfaces |
| **Motion** | **Framer Motion (`^12.0.0`)** | Smooth expandable settings drawer transitions, interactive timeline & word-pop animations |
| **State & Sync** | **React Context (`StudioProvider`) + REST/SSE** | Optimistic `localStorage` persistence offline + automatic `:8000` backend sync once `/health` passes |
| **Verification** | **TypeScript 5 + Vitest 3 + ESLint 9 + GitHub CI** | Strict compile checks, unit tests on URL/reel-count/watermark invariants, zero-error linting |

---

## ⚡ Quick Start in 60 Seconds

### Prerequisites
- **Node.js** `20+` (or `22+`)
- **pnpm** (`npm i -g pnpm`) — *or `npm` / `bun`*

### 1. Clone & Install
```bash
git clone https://github.com/Ayushnot41/ClipperMotion-AI.git
cd ClipperMotion-AI
pnpm install --no-frozen-lockfile
```

### 2. Configure Environment (Optional)
```bash
cp .env.example .env.local
```
> By default, `.env.example` points `NEXT_PUBLIC_API_URL` to `http://localhost:8000`. Even without a running backend, the entire frontend launches immediately in **Studio Preview Mode**.

### 3. Run Development Server
```bash
pnpm dev
```
Open **[http://localhost:3000](http://localhost:3000)** in your browser!

### Production Build & Run
```bash
pnpm build
pnpm start
```

---

## 🔌 Backend API Contract (`http://localhost:8000`)

The frontend connects automatically to any FastAPI / Node media server implementing [API_CONTRACT.md](./API_CONTRACT.md) (`NEXT_PUBLIC_API_URL`, default `http://localhost:8000`):

<details>
<summary><strong>View Full Endpoint Map & Expected Capabilities</strong></summary>

1. **Health & CORS**
   - `GET /health` -> HTTP `200` `{ "ok": true }`
   - CORS allowed for `http://localhost:3000` and `http://127.0.0.1:3000`
2. **Authentication**
   - `POST /api/auth/google` — OAuth sign-in
   - `POST /api/auth/email` — Provider / email session sign-in
   - `GET /api/auth/me` — Bearer token verification
3. **Ingest, Probe & 10–15 Reel Extraction**
   - `POST /api/projects/probe-url` — Live video/stream metadata via `yt-dlp`
   - `POST /api/uploads` — Local video multipart ingest (`mp4`, `mov`, `mkv`, `webm`)
   - `POST /api/projects` — Extract **10–15 unique clips** (`targetClipCount`, default `12`)
   - `GET /api/projects/:id/events` — Real-time **SSE** pipeline stage updates (`fetching` -> `transcribing` -> `analyzing` -> `reframing` -> `completed`)
4. **Clip Editing, B-Roll & 2K Export**
   - `GET /api/clips/:clipId` & `PATCH /api/clips/:clipId`
   - `POST /api/clips/:clipId/broll/suggest`
   - `POST /api/clips/:clipId/export` & `GET /api/exports/:jobId` — Async clean MP4 export (`1080p` / `2k`, `watermark: false`)
5. **Templates, Calendar & Assets Sync**
   - `GET` / `POST` `/api/templates`
   - `GET` / `POST` / `DELETE` `/api/calendar`
   - `GET` / `POST` `/api/assets`

</details>

### Current Component Status

| Layer | Status | Details |
| :--- | :--- | :--- |
| **Next.js 16 Frontend & Studio UI** | ✅ **Complete & Verified** | Passes `tsc --noEmit`, `vitest`, `eslint`, `next build` & live Chrome E2E verification |
| **REST + SSE Integration Client** | ✅ **Ready** | Auto-switches from Studio Preview Mode to Live Engine once `:8000/health` responds `200` |
| **AI Media Processing Backend** | 🔧 **Contract Spec Ready** | Defined in [API_CONTRACT.md](./API_CONTRACT.md) for FastAPI + `yt-dlp` + `faster-whisper` + `ffmpeg` |

---

## 🧪 Verification & Quality Checks

Run the complete local verification suite:

```bash
# 1. Strict TypeScript check
npx tsc --noEmit

# 2. Unit tests (Platform parser, zero-watermark invariants, 10-15 reel generation)
npx vitest run

# 3. ESLint check
npm run lint

# 4. Full production Next.js + Turbopack CSS build
npm run build
```

All checks also run automatically on every push and pull request via [GitHub Actions CI](./.github/workflows/ci.yml).

---

## 📂 Project Structure

```text
ClipperMotion-AI/
├── .github/
│   ├── ISSUE_TEMPLATE/         # Bug report & feature request templates
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml        # Automated tsc + vitest + lint + build CI
├── docs/assets/                # Custom animated SVG banner & block diagrams
├── src/
│   ├── app/                    # Next.js 16 App Router pages (12 routes)
│   │   ├── dashboard/          # Main studio drop-box & projects home
│   │   ├── projects/[id]/      # Stream timeline & 10-15 generated clip cards
│   │   ├── editor/[clipId]/    # Multi-track Pro Clip Studio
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
