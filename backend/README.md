# ClipperMotion local backend

From the repository root, install Python 3.11, FFmpeg and FFprobe (including libx264, AAC and libass). Both media executables must be on PATH, or set FFMPEG_BINARY and FFPROBE_BINARY to their absolute paths.

```shell
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Run the existing Next.js development server with `pnpm dev` and open the dashboard. Its default API address is http://localhost:8000. Use one API process per data directory. This edition is a personal loopback studio. Browser login screens do not grant access to a shared hosted service.

Jobs write SQLite state, private inputs, previews and exports under `~/.clippermotion`. Set CLIPPER_DATA to select another folder. On restart, the worker resumes outstanding projects from completed analysis and clip records. Failed jobs can resume via POST /api/projects/{id}/retry. Google, Twitch, Kick and Apple account integrations and automatic social publication require additional configuration and implementation.

The speech model downloads on first use. Set CLIPPER_WHISPER_MODEL to a local faster-Whisper model directory for offline use. CLIPPER_TRANSCRIBE=0 enables media-only analysis. URL imports use yt-dlp and require network access and an accessible video. CLIPPER_LIVE_SECONDS sets the target live capture window. Scores combine audio energy, frame change, transcript coverage, verbal markers and prompt keyword matches. Short sources can yield fewer clips.

MP4 and FCPXML export read the original media and saved clip trim points. The media smoke test uploads an actual video, changes its trim and decodes downloaded 1080p and 2K files:

```shell
python -m pip install httpx
python -m unittest backend.test_studio -v
```
