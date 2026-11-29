# ClipperMotion AI — Frontend / Backend API Contract

This document defines the exact API contract expected by the Next.js frontend ([src/lib/clip-api.ts](src/lib/clip-api.ts)).
The backend (built separately by Codex) mixes the best capabilities of **OpusClip**, **2short.ai**, and **StreamLadder** while remaining **100% Free with 0 Watermarks** and supporting up to **1080p / 2K QHD (1440p)** exports.

Base URL: `process.env.NEXT_PUBLIC_API_URL` (default `http://localhost:8000`)

### Required Health & CORS Setup
- `GET /health` -> HTTP `200` `{ "ok": true }` (polled by `StudioProvider` on startup to switch between Live Backend and Studio Preview Mode)
- Enable CORS for `http://localhost:3000` and `http://127.0.0.1:3000` (`allow_credentials=True`, methods `GET, POST, PATCH, DELETE, OPTIONS`, headers `*`).

---

## 1. Authentication (Google OAuth + Email + Twitch/Kick)
- `POST /api/auth/google`
  - Body: `{ idToken?: string; accessToken?: string; code?: string; email?: string; name?: string }`
  - Response: `{ user: UserProfile, token: string }`
- `POST /api/auth/email`
  - Body: `{ provider?: "apple" | "twitch" | "kick" | "email", email?: string }`
  - Response: `{ user: UserProfile, token: string }` (or `{ ok: boolean, message: string }`)
- `GET /api/auth/me`
  - Headers: `Authorization: Bearer <token>`
  - Response: `{ user: UserProfile }`

---

## 2. Multi-Platform Ingest & AI Clipping Pipeline
Supports YouTube Videos, YouTube Live Streams / VODs, Twitch VODs/Clips, Kick VODs, Rumble, Vimeo, Zoom, Google Drive, Loom, Riverside, StreamYard, Facebook, LinkedIn, X/Twitter, and local file uploads.

- `POST /api/projects/probe-url`
  - Body: `{ url: string }`
  - Response: `{ platform: PlatformId, title: string, channel: string, durationSec: number, isLiveOrVod: boolean, thumbnailUrl: string, maxResolution: "1080p" | "2k" | "4k" }`
- `POST /api/projects`
  - Body: `CreateProjectPayload` (includes `targetClipCount?: number`, default `12`, expected range `10`–`15`)
  - Must extract **10 to 15 unique, high-engagement viral clips** per YouTube video / livestream / uploaded source, each with distinct timestamps, hook, title, transcript, and 0–99 Virality Score.
  - Response: `{ project: Project }`
- `POST /api/uploads` (`multipart/form-data`)
  - Field: `file` (`mp4`, `mov`, `mkv`, `webm`)
  - Response: `{ uploadId: string, filename: string, sizeBytes: number, durationSec: number }`
- `GET /api/projects`
  - Response: `{ projects: Project[] }`
- `GET /api/projects/:id`
  - Response: `{ project: Project }`
- `GET /api/projects/:id/events` (SSE)
  - Emits: `{ stage: ProjectStatus, progress: number, message: string, project?: Project }`
- `POST /api/projects/:id/retry`
- `GET /api/projects/:id/moments?q=<query>`
- `POST /api/projects/:id/markers`
- `POST /api/projects/:id/rerank`
- `DELETE /api/projects/:id`

---

## 3. Clips, Virality Score & Pro Editor Mutations
- `GET /api/clips/:clipId`
  - Response: `{ clip: Clip, project: Project }`
- `GET /api/clips/:clipId/stream` & `GET /api/clips/:clipId/thumbnail`
- `PATCH /api/clips/:clipId`
  - Body: Partial `Clip` editor fields (`title`, `sourceStartSec`, `sourceEndSec`, `transcript`, `captionStyle`, `layout` incl. `protectedRegion`, `bRoll`, `overlays`, `audio`, `feedback`)
  - Response: `{ clip: Clip }`
- `POST /api/clips/:clipId/variants`
  - Body: `{ aspectRatio: AspectRatio, layoutMode?: LayoutMode, captionPresetId?: CaptionPresetId }`
- `POST /api/clips/:clipId/broll/suggest`
  - Body: `{ prompt: string, timestampSec: number }`
  - Response: `{ segments: BRollSegment[] }`

---

## 4. 1080p / 2K Zero-Watermark Export
- `POST /api/clips/:clipId/export`
  - Body: `{ quality: "1080p" | "2k", aspectRatio: AspectRatio, format: "mp4" | "xml", watermark: false }`
  - Response: `{ jobId: string, status: "queued" | "rendering" | "ready", downloadUrl?: string, progress: number }`
- `GET /api/exports/:jobId`
  - Response: `{ jobId: string, status: "queued" | "rendering" | "ready" | "failed", progress: number, downloadUrl?: string }`
- `GET /api/exports/:jobId/download`

---

## 5. Brand Templates, Social Calendar & Asset Library
- `GET /api/templates` & `POST /api/templates` & `DELETE /api/templates/:id`
- `GET /api/calendar` & `POST /api/calendar` & `PATCH /api/calendar/:postId` & `DELETE /api/calendar/:postId`
- `GET /api/assets` & `POST /api/assets` & `DELETE /api/assets/:assetId`
