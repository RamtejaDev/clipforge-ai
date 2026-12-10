---
title: ClipForge AI API
emoji: 🎬
colorFrom: yellow
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# ClipForge AI API

FastAPI + FFmpeg + MediaPipe container for the ClipForge AI clipping engine.

Use this directory as the root of a Hugging Face Docker Space. The included
`Dockerfile`:

- installs FFmpeg, DejaVu fonts, OpenCV, and MediaPipe
- bundles `assets/models/blaze_face_full_range.tflite`
- runs as UID 1000 with writable `/app/data`
- listens on `PORT`, defaulting to `7860`

## Required Space secrets

Set these in **Settings → Variables and secrets**:

- `GROQ_API_KEY`
- `DEEPSEEK_API_KEY`
- `RAZORPAY_KEY_ID`
- `RAZORPAY_KEY_SECRET`
- `RAZORPAY_WEBHOOK_SECRET` (recommended)
- `CORS_ORIGINS` = your deployed frontend origin, e.g.
  `https://clipforge.example.com`
- `ENVIRONMENT` = `production`

Optional: `FACE_DETECTOR_BACKEND`, `FACE_SAMPLE_SECONDS`,
`FACE_WINDOW_SECONDS`, `SUBTITLE_TELUGU_FONT`, `CLIPFORGE_DATA_DIR`.

## Health

```text
GET /api/health
```

Free Hugging Face Spaces sleep after inactivity and use ephemeral storage.
Generated media and in-progress jobs are lost on restart; configure persistent
storage or move media to object storage before taking production traffic.
