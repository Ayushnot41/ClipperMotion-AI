# Contributing to ClipperMotion AI

Thank you for helping make **ClipperMotion AI** faster, cleaner, and accessible for every creator for free without watermarks.

## Quick Setup
```bash
git clone https://github.com/Ayushnot41/ClipperMotion-AI.git
cd ClipperMotion-AI
pnpm install
cp .env.example .env.local
pnpm dev
```

## Before Opening a Pull Request
Make sure every check passes with zero errors:
```bash
npx tsc --noEmit
npx vitest run
npm run lint
npm run build
```

## Architecture & Scope Rules
- **Frontend (`src/`)**: Next.js 16 App Router UI, client studio state, and `src/lib/clip-api.ts`. Keep **Studio Preview Mode** functional when no backend is running.
- **Zero-Watermark Invariant**: All templates, projects, clips, and export requests must keep `watermark: false` and `watermarkEnabled: false`.
- **Backend Integration**: Any new API endpoints must stay documented in [API_CONTRACT.md](./API_CONTRACT.md).
- **Security**: Never commit `.env*` secrets, `*.key`, `*.pem`, or `node_modules/`.
