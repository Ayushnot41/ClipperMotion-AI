# 100% Free Deployment Guide — ClipperMotion AI

This guide deploys **ClipperMotion AI** online completely for **\$0/month** (no credit card required on Hugging Face Spaces + Vercel Hobby):
- **Frontend (Next.js 16):** Deployed on **Vercel Hobby (Free)**
- **Backend (FastAPI + FFmpeg + faster-Whisper + OpenCV):** Deployed via Docker on **Hugging Face Spaces (Free — 2 vCPU, 16 GB RAM)** *(recommended over Render Free 512 MB RAM, because Whisper speech transcription needs >1 GB RAM)*

---

## Step 1 — Deploy Backend Free on Hugging Face Spaces (Docker)
1. Go to **https://huggingface.co/new-space** (create a free account if needed).
2. Fill in:
   - **Space name:** `clippermotion-api`
   - **License:** `MIT`
   - **Select the Space SDK:** choose **Docker → Blank**
   - **Visibility:** Public (or Private)
   - Click **Create Space**.
3. Upload or push the backend files (`backend/` + `backend/Dockerfile`) to that Space repo (or in Space UI → **Files → Add file → Create `Dockerfile`** and copy the contents of `backend/Dockerfile`, plus upload the `backend/` folder).
   > Note: Because `backend/Dockerfile` sets `EXPOSE 7860` and reads `${PORT:-7860}`, it runs automatically on Hugging Face Spaces with zero manual port edits!
4. In your Space **Settings → Variables and secrets**, add:
   - `CLIPPER_LOCAL` = `1`
   - `CLIPPER_REQUIRE_AUTH` = `0`
   - `CLIPPER_ALLOW_VERCEL_PREVIEWS` = `1`
   - `CLIPPER_MODEL` = `tiny.en`
   - *(Optional, after Step 2)* `CLIPPER_FRONTEND_ORIGINS` = `https://your-vercel-app.vercel.app`
5. Wait ~3–4 minutes for the Docker build to finish. Copy your live backend URL:
   - Example: `https://ayushnot41-clippermotion-api.hf.space`
   - Test `https://your-space-url.hf.space/health` in browser → should show `{"ok":true,...,"ffmpegReady":true}`.

---

## Step 2 — Deploy Frontend Free on Vercel
1. Go to **https://vercel.com/new** and sign in with your GitHub account (`Ayushnot41`).
2. Import **`Ayushnot41/ClipperMotion-AI`**.
3. Framework Preset stays **Next.js** (Root Directory `.`).
4. Under **Environment Variables**, add:
   - Name: `NEXT_PUBLIC_API_URL`
   - Value: `https://your-space-url.hf.space` *(no trailing slash!)*
   - *(Optional)* `NEXT_PUBLIC_APP_NAME` = `ClipperMotion AI`
5. Click **Deploy**.
6. Open your live Vercel URL (`https://clippermotion-ai.vercel.app`) — you will see **Engine Connected** in the top right!

---

## Alternative Free Backend Host (Render Free Tier)
A pre-configured [`render.yaml`](./render.yaml) is already included at the repo root:
1. Go to **https://dashboard.render.com/blueprints** → **New Blueprint Instance** → select `Ayushnot41/ClipperMotion-AI`.
2. Render creates `clippermotion-ai-backend` automatically. Set `CLIPPER_MODEL=tiny.en` or `CLIPPER_TRANSCRIBE=0` if testing inside Render's 512 MB RAM free tier, and paste the resulting `https://clippermotion-ai-backend.onrender.com` into Vercel's `NEXT_PUBLIC_API_URL`.

---

## Running Locally on Windows (`Z:\ClipperMotion Ai`) Without `[Errno 10048]`
Both launchers now automatically clear any existing process holding port `8000` / `3000` before starting:
- **Backend only:**
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File "Z:\ClipperMotion Ai\backend\start.ps1"
  ```
- **Full stack (Backend `:8000` + Frontend `:3000`):**
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File "Z:\ClipperMotion Ai\start-studio.ps1"
  ```
