---
title: ClipForge AI API
emoji: 🎬
colorFrom: yellow
colorTo: gray
sdk: gradio
sdk_version: 6.33.0
python_version: "3.12"
app_file: app.py
pinned: false
---

# ClipForge AI API

FastAPI + FFmpeg + MediaPipe backend for the ClipForge AI clipping engine, packaged
as a Hugging Face **Gradio SDK** Space.

`app.py` keeps FastAPI as the host application so every `/api/*` route from
`app.main` keeps working. A small Gradio status page is mounted at `/`. The
server binds `0.0.0.0:7860` (or `PORT` when provided).

## Files

- `app.py` — Gradio SDK entrypoint; mounts the existing FastAPI app.
- `requirements.txt` — includes `gradio==6.33.0` plus the engine dependencies.
- `packages.txt` — FFmpeg, Noto/DejaVu fonts, and OpenCV/MediaPipe runtime libraries.
- `Dockerfile` — still available for Render or a Hugging Face Docker SDK Space;
  the Gradio SDK ignores it.

## CORS

`app.py` adds `https://clipforge-ai-plum.vercel.app` to `CORS_ORIGINS` before the
FastAPI app loads. Add more allowed origins by setting `CORS_ORIGINS` as a Space
variable (comma-separated); the Vercel origin is always preserved.

## ZeroGPU note

This Space runs on ZeroGPU, whose supervisor refuses to start an app that exposes
no `@spaces.GPU` handler. `app.py` therefore includes a tiny "Check API status"
button decorated with `@spaces.GPU(duration=60)`. It performs no GPU work; the
API, FFmpeg, MediaPipe, and the job queue remain CPU-only.

## Required Space secrets

Set these in **Settings → Variables and secrets**:

- `GROQ_API_KEY`
- `DEEPSEEK_API_KEY`
- `RAZORPAY_KEY_ID`
- `RAZORPAY_KEY_SECRET`
- `RAZORPAY_WEBHOOK_SECRET` (recommended)
- `ENVIRONMENT` = `production`

Optional: `CORS_ORIGINS`, `FACE_DETECTOR_BACKEND`, `FACE_SAMPLE_SECONDS`,
`FACE_WINDOW_SECONDS`, `SUBTITLE_TELUGU_FONT`, `CLIPFORGE_DATA_DIR`.
For YouTube bot checks on cloud IPs, add `YTDLP_COOKIES_B64` (base64 Netscape
cookies); it is decoded to `/tmp/yt_cookies.txt` at startup. Public videos also
fall back through the `tv_embedded`, `android`, and `web` clients.

Do not put secrets in `app.py`, `requirements.txt`, or the repository.

## Health

```text
GET /
GET /api/health
GET /docs
```

Free Hugging Face Spaces sleep after inactivity and use ephemeral storage.
Generated media and in-progress jobs are lost on restart; configure persistent
storage or move media to object storage before taking production traffic.
