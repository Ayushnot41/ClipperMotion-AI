# ClipperMotion AI — Backend Build & Verification Record

- **Date:** 2026-11-30
- **Checkout:** `Z:\ClipperMotion Ai` (`NTFS`, Fixed drive)
- **Repository:** `https://github.com/Ayushnot41/ClipperMotion-AI` (`main`, integrated from PR #2 `origin/backend/media-pipeline` `0d4debc` + `b8e4524`)
- **Entry Point:** `backend.app:app`
- **One-Line Backend Launch Command:**
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File "Z:\ClipperMotion Ai\backend\start.ps1"
  ```
- **Studio URLs:** Frontend `http://localhost:3000` (and `http://127.0.0.1:3000`), Backend `http://localhost:8000` (`127.0.0.1:8000`)

---

## Automated Verification (`pytest`)
Command:
```powershell
& "Z:\ClipperMotion Ai\backend\.venv\Scripts\python.exe" -m pytest "Z:\ClipperMotion Ai\backend\tests" -o "cache_dir=Z:\ClipperMotion Ai\backend\.cache\pytest" -v
```
Result: **`6 passed in 52.07s` (`0` failed, `0` skipped)**
1. `test_default_data_dir_stays_inside_backend` — verifies default SQLite DB resolves to `backend/data` and media storage to `backend/storage` (no `~/.clippermotion` writes).
2. `test_health_cors_auth_and_strict_mode` — `/health`, CORS (`http://localhost:3000`), `/api/auth/google`, `/api/auth/email`, `/api/auth/login`, `/api/auth/local`, `/api/auth/me`, strict `401` under `CLIPPER_REQUIRE_AUTH=1`.
3. `test_probe_url_fallback_and_validation` — `/api/projects/probe-url`, `/api/media/probe-url` alias, URL validation (`422`).
4. `test_audio_only_upload_and_silent_video_shortfall` — `.wav` audio-to-MP4 normalization, silent video (`with_audio=False`), honest `shortfallReason` without fabricating words or duplicating footage.
5. `test_long_video_12_unique_clips_editor_exports_and_restart` — 135s upload yielding `12` unique disjoint clips, SSE `/api/projects/{id}/events`, `/api/clips/{id}/stream` range playback, markers, rerank, edit variants, B-roll suggestion, `PATCH /api/clips/{id}` + `422` trim guard, `1080p` (`1080×1920`) & `2k` (`1440×2560`) H.264/AAC MP4 exports decoded cleanly through EOF (`ffmpeg -v error -xerror -f null -`), `FCPXML v1.9` XML export, Templates/Calendar(`{posts}`)/Assets CRUD, and restart persistence across fresh `TestClient`.
6. `test_unavailable_url_source_fails_cleanly` — unavailable remote video transitions cleanly to `failed` with actionable `statusMessage`.

---

## End-to-End Frontend UI & Browser-Downloaded Media Proof
- **Real Speech Input (`faster-whisper tiny.en`):** `spoken_demo.mp4` (`10.25s`, `640×360`, H.264/AAC, `25` transcribed English words) uploaded cleanly via `http://localhost:3000/dashboard` after email sign-in (`creator@clippermotion.ai`), showing green **Engine Connected** badge.
- **SSE + Editor Persistence:** SSE `/events` completed and opened `/projects/1a69bb7638674acc8869e356cce3b36f` (`3` unique clips). Edited Clip `#2` title to `"Edited Live Showcase Clip"` in `/editor/1a69bb7638674acc8869e356cce3b36f-2` (`PATCH -> 200 OK`), reloaded page, and verified persistence.
- **Browser-Downloaded 1080×1920 MP4:**
  - Verified copy inside backend exports: `Z:\ClipperMotion Ai\backend\storage\exports\verified-ClipperMotion-clip-2-1080p.mp4`
  - Original browser download path: `C:\Users\ayush\.gemini\antigravity\brain\c9b46172-2680-483e-a855-b025d9291d12\browser_sandbox\downloads\ClipperMotion-clip-2-1080p.mp4`
  - Measured specs (`media.inspect` + full FFmpeg EOF decode):
    - Size: **`438,382` bytes**
    - Dimensions: **`1080 × 1920`** (`9:16` 1080p)
    - Duration: **`2.667s`**
    - Codecs: **`h264` video + `aac` audio** (`audio: True`)
    - Visual & Playback Verification: Live UI `<video>` playback advanced `0:00 -> 0:01 -> 0:02` (`Pause clip` state, slider advancing, `HTTP 206`), extracted MP4 frame at `0.8s` confirmed OpenCV face tracking + burned kinetic MOZI captions (`THE SECRET`) + AI hook banner + **0 watermarks**.

---

## Coverage & Known Unverified External Providers
- **Verified locally end-to-end:** Local MP4/WAV upload, `faster-whisper tiny.en` word transcription, OpenCV face-tracked `9:16` framing, `.ass` burned captions, `1080p` (`1080×1920`) & `2k` (`1440×2560`) H.264/AAC MP4 exports, `FCPXML v1.9` timeline export, Pro Clip Editor CRUD/variants/markers/rerank/B-roll, Templates/Calendar/Assets CRUD.
- **Partially verified / untested external providers:** Remote URL probe fallback & unavailable-source error handling passed cleanly; live external YouTube, Twitch VOD, Kick, and live broadcast stream downloads (`yt-dlp`), Google OAuth `id_token` verification (`GOOGLE_CLIENT_ID`), SMTP challenge delivery (`SMTP_HOST`), and importing `.fcpxml` directly inside Apple Final Cut Pro / Adobe Premiere Pro remain untested in this offline/local verification pass.
- **Playback audio note:** Audio stream existence (`aac`), valid decoding through EOF (`ffmpeg -xerror -f null -`), and live visual `<video>` UI advancement (`HTTP 206` stream) were directly verified; audible hardware speaker output was not listened to physically in the headless browser sandbox.
