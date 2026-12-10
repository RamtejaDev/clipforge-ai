# ClipForge AI

Turn one long YouTube video into three vertical, captioned Reels.

ClipForge AI now ships a complete MVP flow with a retention-focused edit:

1. Paste a YouTube URL or upload an MP4/MOV/MKV file in the Next.js Studio.
2. A background FastAPI worker downloads or accepts the video and processes it.
3. DeepSeek finds complete micro-stories with a 3-second pattern interrupt,
   open loop, and satisfying payoff, and writes a 4–5 word hook headline.
4. MediaPipe/OpenCV computes one stable 9:16 speaker crop per clip, smoothed
   over two-second windows.
5. FFmpeg adds a top/bottom cinematic vignette, clean 3–4 word phrase captions
   in the right Latin/Telugu font, and a hook banner.
6. Preview all three Reels for free with a subtle `ClipForge AI` watermark.
7. Pay ₹49 through Razorpay Checkout (UPI, cards, netbanking) to unlock clean
   1080 × 1920 MP4 downloads.

## Repository layout

```text
clipforge-saas/
├── backend/
│   ├── app/
│   │   ├── config.py         # Environment + app settings
│   │   ├── job_manager.py    # Async queue, preview/poster rendering
│   │   ├── main.py           # FastAPI routes and app factory
│   │   ├── payments.py       # Razorpay orders, verification, webhooks
│   │   ├── store.py          # SQLite-backed job and payment state
│   │   └── __init__.py
│   ├── assets/models/        # Bundled MediaPipe face detector
│   ├── assets/fonts/         # Noto Sans Telugu Bold + OFL license
│   ├── assets/overlays/      # Pre-rendered 1080x1920 vignette
│   ├── engine.py             # Standalone video processing engine
│   ├── app.py                # Hugging Face Gradio SDK entrypoint
│   ├── packages.txt          # Hugging Face apt packages (FFmpeg, fonts, libs)
│   ├── data/                 # SQLite DB + private job media (ignored by git)
│   ├── outputs/              # CLI engine outputs (ignored by git)
│   ├── Dockerfile            # Render / Docker SDK container
│   ├── .dockerignore
│   ├── render.yaml           # Optional Render Blueprint
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── .env.example
│   └── .env                  # Local secrets (ignored by git)
├── frontend/
│   ├── src/app/
│   │   ├── studio/           # Interactive SaaS workflow
│   │   ├── page.tsx          # Marketing landing page
│   │   └── layout.tsx
│   ├── src/lib/api.ts        # Typed API client
│   ├── src/types/razorpay.d.ts
│   ├── .env.local.example
│   └── package.json
├── .editorconfig
├── .gitignore
└── README.md
```

## Toolchain

| Tool | Verified version |
| --- | --- |
| Python | 3.13.15 |
| Node.js | 24.21.0 |
| npm | 12.0.2 |
| FFmpeg / FFprobe | 9.1 full build (libass, libx264) |
| yt-dlp | 2026.12.06 |
| MediaPipe | 1.3.0 (Tasks FaceDetector) |
| OpenCV | 5.1.0 |
| Next.js | 16.5.1 |
| React | 19.3.1 |

The backend virtual environment is installed at `backend/.venv`.

For development checks:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\ruff.exe check engine.py app
```


## 1. Configure the backend

Edit `backend/.env`:

```dotenv
GROQ_API_KEY=gsk_...
DEEPSEEK_API_KEY=sk-...

RAZORPAY_KEY_ID=rzp_test_...
RAZORPAY_KEY_SECRET=...
# Recommended for recovery when checkout callbacks are lost:
RAZORPAY_WEBHOOK_SECRET=...

ENVIRONMENT=development
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

The price is enforced server-side at **₹49 (4,900 paise)**. It is not accepted
from the browser.

### Razorpay setup

1. Create a Razorpay account and generate API keys under
   **Account & Settings → API Keys**.
2. Start with `rzp_test_...` keys. Switch to live keys only after KYC/compliance
   is complete.
3. UPI and card methods are controlled by the payment methods enabled on the
   Razorpay account.
4. For webhook recovery, add this endpoint in the Razorpay dashboard:

   ```text
   https://YOUR_API_DOMAIN/api/payments/razorpay/webhook
   ```

   Subscribe to `payment.captured` and `order.paid`, then set the same webhook
   secret in `RAZORPAY_WEBHOOK_SECRET`. Razorpay cannot reach `localhost`
   directly; use a tunnel for local webhook testing.

Never commit `backend/.env`.

### Legal pages for Razorpay KYC

The public site includes `/privacy`, `/terms`, `/refund`, and `/contact`, with
links in the footer of every page and a payment-consent line in the Studio.
Razorpay reviewers generally look for the business name, a working support
email, pricing, and complete privacy, terms, and refund policies.

All identity values are centralised in `frontend/src/lib/legal.ts`. Current
values are **ClipForge AI**, **seetaramateja568@gmail.com**, and **India**
(location only). Before submitting KYC, replace the email with a business
support address and add a full registered address, phone number, and the
jurisdiction city if you have them. Also update the date in that file whenever
the policies change.

### Optional backend settings

| Variable | Purpose |
| --- | --- |
| `GROQ_WHISPER_MODEL` | Defaults to `whisper-large-v3`. |
| `DEEPSEEK_MODEL` | Defaults to `deepseek-chat`. |
| `YTDLP_COOKIES_FILE` | Netscape cookies file if YouTube blocks downloads. |
| `YTDLP_COOKIES_B64` | Base64 Netscape cookies; decoded to `/tmp/yt_cookies.txt` on startup. |
| `YTDLP_JS_RUNTIME` | `deno`, `node`, or `bun` for YouTube JS challenges; auto-detected. |
| `YTDLP_REMOTE_COMPONENTS` | Remote EJS challenge solver; defaults to `ejs:github`. |
| `CLIPFORGE_DATA_DIR` | Persistent directory for SQLite + generated media. |
| `MAX_CONCURRENT_JOBS` | Worker count, 1–4. Default 1 to protect CPU. |
| `ENGINE_LANGUAGE` | Optional Whisper language hint. |
| `ENGINE_CLIP_SECONDS` | Maximum clip length, default 90. |
| `ENGINE_MIN_CLIP_SECONDS` | Minimum clip length, default 30. |
| `ENGINE_FPS` | Output FPS, default 30. |
| `SUBTITLE_FONT` | Latin caption font; defaults to Arial Black. |
| `SUBTITLE_TELUGU_FONT` | Telugu caption font; defaults to Noto Sans Telugu. |
| `SUBTITLE_FONT_SIZE` | Caption size in the 1080 × 1920 space. |
| `SUBTITLE_ACTIVE_COLOR` | ASS BGR neon accent color; default `00FFEF`. |
| `FACE_DETECTOR_BACKEND` | `auto`, `mediapipe`, or `opencv`. |
| `MEDIAPIPE_FACE_MODEL_PATH` | Face model override. |
| `FACE_SAMPLE_SECONDS` | Face sample interval, default `0.4`. |
| `FACE_WINDOW_SECONDS` | Smoothing window for the one stable crop, default `2.0`. |

## 2. Start the backend

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/health
- Job media and SQLite data live in `backend/data/` by default.

The API uses an in-process async queue with SQLite state. Jobs that were queued
survive a restart and are requeued; a job actively processing during a restart is
marked failed with a retry message.

## 3. Start the frontend

```powershell
cd frontend
npm run dev
```

Open http://localhost:3000/studio.

The API URL defaults to `http://localhost:8000`. Override it in
`frontend/.env.local`:

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Production checks:

```powershell
npm run lint
npm run build
```

## Deployment (Hugging Face Spaces / Render)

### Hugging Face Spaces (Gradio SDK)

`backend/` is ready to use as the root of a **Gradio SDK** Space. Its
`backend/README.md` already contains:

```yaml
sdk: gradio
sdk_version: 6.33.0
app_file: app.py
```

- `app.py` keeps FastAPI as the host application, so every `/api/*` route from
  `app.main` keeps working. A Gradio status page is mounted at `/`.
- It listens on `GRADIO_SERVER_PORT`, then `PORT`, defaulting to `7860`.
- Before importing the API, it adds `https://clipforge-ai-plum.vercel.app` to
  `CORS_ORIGINS`. Add more origins with the `CORS_ORIGINS` Space variable; the
  Vercel origin is always preserved.
- `packages.txt` installs FFmpeg, Noto/DejaVu fonts, and the OpenCV/MediaPipe
  runtime libraries.
- `requirements.txt` pins `gradio==6.33.0` alongside the engine dependencies.

Steps:

1. Create a **Gradio** Space.
2. Use the `backend/` directory as the Space repository root.
3. Add these Space secrets/variables:
   `GROQ_API_KEY`, `DEEPSEEK_API_KEY`, `RAZORPAY_KEY_ID`,
   `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`,
   `ENVIRONMENT=production`, and optionally `CORS_ORIGINS`.
4. Deploy the Next.js frontend separately (Vercel is a good free fit) and point
   `NEXT_PUBLIC_API_URL` at the Space URL.

Health checks: `/api/health`, interactive API docs at `/docs`, and the Gradio
status page at `/`.

Hugging Face free Spaces sleep after inactivity and have ephemeral storage.
In-progress jobs and uploaded media do not survive a restart; use paid persistent
storage or object storage for production.

### Docker (Render or Docker SDK)

The backend also includes a self-contained image at `backend/Dockerfile`:

- Python 3.11 slim
- FFmpeg, fontconfig, DejaVu fonts
- MediaPipe, OpenCV, bundled BlazeFace model
- Deno for yt-dlp's YouTube JavaScript challenge solver
- Non-root `user` with UID 1000
- Configurable `PORT` (default `7860`, recommended Hugging Face port)
- Persistent-data path `/app/data` via `CLIPFORGE_DATA_DIR`
- `.env` excluded from the build context; inject secrets through the platform

Build locally from the backend directory:

```powershell
cd backend
docker build -t clipforge-api .
docker run --rm -p 7860:7860 --env-file .env clipforge-api
```

Docker was not available on the development machine used for this upgrade, so
the image definition was prepared and statically reviewed but not built here.

For a **Docker SDK** Space instead of Gradio, use `backend/` as the root and set
the Space README frontmatter to `sdk: docker` with `app_port: 7860`. The Gradio
entrypoint is ignored in that mode.

### Render

The `backend/render.yaml` Blueprint config can be used from the `backend/`
directory. Render supplies `PORT`, which the container command respects. Set the
secret env vars in the dashboard and set `CORS_ORIGINS` to the deployed frontend
URL. Free Render services spin down and do not provide a persistent disk by
default; attach a disk on a paid instance and keep
`CLIPFORGE_DATA_DIR=/app/data` to retain SQLite and media. If memory is tight on
the free instance, set `FACE_DETECTOR_BACKEND=opencv`; the tracked crop still
works, using the lighter Haar detector.

The image also installs Deno, which yt-dlp uses by default for YouTube
JavaScript challenges. Local development auto-selects Deno/Node/Bun when present
and enables yt-dlp's recommended `ejs:github` remote component.

For either platform, the API is exposed at `/api/*` and Swagger at `/docs`.

## User flow

```text
Studio form (YouTube URL or file upload)
   │  POST /api/jobs  or  POST /api/jobs/upload
   ▼
SQLite job row → async queue → engine.py in a worker thread
   │                               │
   │                               ├─ live progress written to SQLite
   │                               ▼
   │                    3 clean 1080×1920 clips
   │                               │
   │                    watermark preview + poster
   ▼                               ▼
GET /api/jobs/{id} 1s poll    720×1280 preview streams
   │
   ├─ free: preview + ₹49 paywall
   └─ paid: private 1080×1920 downloads unlocked
```

### API endpoints

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/jobs` | None | Create and queue a job from a YouTube URL. |
| `POST` | `/api/jobs/upload` | None | Upload an MP4/MOV/MKV (≤500 MB) and queue the same pipeline. |
| `GET` | `/api/jobs/{job_id}` | `X-Job-Token` | Live status, progress, clip URLs, payment state. |
| `GET` | `/api/jobs/{job_id}/clips/{n}/preview` | `?token=` | Stream the watermarked preview. |
| `GET` | `/api/jobs/{job_id}/clips/{n}/poster` | `?token=` | Preview poster image. |
| `GET` | `/api/jobs/{job_id}/clips/{n}/download` | `?token=` | Clean HD download; requires paid status. |
| `GET` | `/api/payments/config` | None | Public Razorpay checkout availability and price. |
| `POST` | `/api/payments/razorpay/order` | `X-Job-Token` | Create or reuse a Razorpay order. |
| `POST` | `/api/payments/razorpay/verify` | `X-Job-Token` | Verify signature, capture, and unlock the pack. |
| `POST` | `/api/payments/razorpay/webhook` | Signature | Recovery webhook for captured payments. |

Each created job returns a one-time `access_token`. Only its SHA-256 hash is
stored in SQLite. The Studio keeps the raw token in this browser's local storage
so a refresh can restore the active job. Clean source clips are never exposed by
a static directory; all media is resolved against the job's private directory.

Direct uploads are streamed to `jobs/<job_id>/source.mp4` in 1 MB chunks. The
API probes the file before queueing, rejects anything over 500 MB with `413`,
and deletes rejected temporary files. Uploaded masters are removed after the
clean clips and previews have been rendered.

## How the engine works

```text
YouTube URL
    │
    ▼
yt-dlp (≤720p MP4)
    ▼
FFmpeg → mono 16 kHz MP3
    │
    ├─ ≤20 MB ──────────────┐
    └─ larger → 2,500s chunks ┤
                              ▼
                  Groq whisper-large-v3
                  verbose_json + word timestamps
                              │
                              ▼
                     transcript.json
                              │
                              ▼
              DeepSeek Indian/Telugu story editor
              → clean ASR in context, complete arc, 30–90s, 4–5 word headline
                              │
                              ▼
              snap cuts to word boundaries
                              │
                              ▼
        MediaPipe faces sampled every 0.4s → median per 2s window
        → one stable crop per clip (OpenCV Haar fallback)
                              │
                              ▼
          FFmpeg static crop → 1080×1920 + vignette overlay
          + one phrase caption event per 3–4 words
          + top hook banner
                              │
                              ▼
          3 clean clips + manifest
                              │
                              ▼
        720×1280 watermarked previews + posters
```

### Engine details

- DeepSeek is prompted as an Indian/Telugu podcast and storytelling editor. It
  first reconstructs likely broken ASR words from context, then selects three
  emotionally gripping, funny, or insightful standalone stories. Durations are
  flexible between 30 and 90 seconds; cuts land on natural breath/hook starts
  and complete punchlines or emotional payoffs. Each clip carries a 4–5 word
  `hook_headline`.
- Audio is chunked below Groq's 25 MB limit; word timestamps are shifted back to
  the full-video timeline.
- If Groq omits the optional `words` array, the engine estimates timing from
  segment timestamps and flags `word_timestamps_fallback` in `transcript.json`.
- Face detection samples frames at 0.4-second intervals, tracks the active face
  with temporal continuity, takes a median per 2-second window, then takes one
  median position for the whole clip. That produces one stable crop window per
  clip. There are no per-frame crop expressions. MediaPipe full-range is used
  when available; OpenCV Haar is the fallback; no face yields a centered crop.
- Rendering removes the heavy `zoompan` path. A single static crop is followed by
  `setpts=PTS-STARTPTS` / `asetpts=PTS-STARTPTS`, CFR output, `-async 1`,
  `libx264 -preset veryfast -crf 20`, and AAC 192 kbps with `-aac_coder fast`.
  The fast AAC coder avoids a pathological stall in FFmpeg's native twoloop AAC
  encoder on some source audio while keeping standard AAC output. A pre-rendered
  PNG supplies the subtle top/bottom vignette.
- Captions are one stable ASS event per 3–4 word phrase. There are no per-word
  events, no timed color transforms, and no layout jitter. Each phrase renders as
  white copy in a semi-opaque dark box above the Reels bottom-UI safe zone.
  Telugu-script clips automatically use bundled Noto Sans Telugu Bold with a
  `fontsdir` passed to libass; Latin clips use Arial Black / DejaVu Sans.
- The top banner shows the generated hook headline on a translucent black strip
  with a neon underline.
- Groq and DeepSeek retry `429`/`5xx` responses with backoff and respect
  `Retry-After`.
- The free preview re-encodes at 720×1280 with a subtle watermark and a JPEG
  poster frame. Paid downloads remain clean, watermark-free 1080×1920 MP4s.

## Standalone engine (CLI)

The engine still works independently of the API:

```powershell
.\backend\.venv\Scripts\python.exe .\backend\engine.py "https://youtu.be/VIDEO_ID"
```

Useful flags: `--num-clips`, `--clip-seconds` (default 90),
`--min-clip-seconds` (default 30), `--language`, `--output-dir`, `--font`,
`--fps`, `--no-face-tracking`, `--face-detector auto|mediapipe|opencv`,
`--cleanup`, `--debug`.

CLI output goes to `backend/outputs/<video-title>_<video-id>/` and includes the
MP4s, ASS caption files, transcript, selection, and manifest.

## Verification performed

- [x] Direct upload endpoint: 202 for a valid MP4, 400 for bad extensions/content, private `source.mp4` + `source.json`, temp cleanup
- [x] Local-source pipeline rendered a 1080×1920 clip without a YouTube download
- [x] Job manager forwarded `source.mp4`/original title and removed the master after previews
- [x] Live yt-dlp metadata and a 19s download succeeded via the `tv_embedded` fallback (source was 320×240)
- [x] `YTDLP_COOKIES_B64` decoded to a private cookies file; invalid base64 stayed non-fatal
- [x] Python/Ruff/compile checks
- [x] Next.js ESLint and production build
- [x] Live DeepSeek Indian/Telugu editor prompt returned three complete arcs with 4–5 word headlines
- [x] MediaPipe full-range and OpenCV fallback face detection verified
- [x] Stable two-second-window crop calculation, no per-frame crop path
- [x] Phrase captions, Noto Sans Telugu font, dark phrase box, top hook banner
- [x] Mid-cut flash/beep test after the AAC fix: a 0.5s mid-source cut rendered in 5.5s with audio and video markers both at 1.5s/3.5s/5.5s/7.5s (0 ms drift), both streams starting at 0, and equal 8.000s durations
- [x] Job-manager integration after the AAC fix: two clips processed in 3.9s, clean/preview/poster files generated, previews at 720×1280, hook headlines preserved
- [x] Local reframed render verified at 1080×1920 with explicit PTS/APTS reset
- [x] Watermarked preview render plus 540×960 poster
- [x] FastAPI background queue with injected media
- [x] Token protection, preview streaming, HTTP range support
- [x] Unpaid download returns `402`; verified payment unlocks it
- [x] Razorpay signature/capture route tested against a fake Razorpay service
- [x] Studio tested with mocked progress, completed, paid, desktop, and mobile states
- [ ] Docker image build (Docker was not installed on the development machine)
- [ ] Live Razorpay checkout (requires `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET`)

## Security and production notes

This is a working MVP, not yet a hardened multi-tenant production deployment.

Before taking real traffic:

- Put the API behind HTTPS, set strict `CORS_ORIGINS`, and never expose `.env`.
- Add user accounts/authentication and per-user rate limits; the current access
  model is a UUID job id plus a per-job bearer token.
- Replace the in-process queue with Redis/Celery/RQ (or a managed job queue) for
  multi-instance deployments and crash-safe retries. The SQLite store is
  acceptable for a single API instance.
- Store completed media in S3/R2 and issue short-lived signed URLs. Current media
  URLs carry the job token in the query string so they can be fetched by
  `<video>` and download links.
- Add retention/deletion jobs for customer media and API logs.
- Add live Razorpay keys, a registered webhook, and production payment testing
  before charging customers.
- The bundled BlazeFace model comes from Google MediaPipe. Review the upstream
  model-card/license terms before commercial redistribution.
- Smart reframing adds MediaPipe/OpenCV memory overhead. On constrained free
  tiers, set `FACE_DETECTOR_BACKEND=opencv` or disable face tracking in the
  worker if needed.
- Newer yt-dlp can fetch a remote EJS challenge-solver component from GitHub for
  YouTube. The image pins yt-dlp and Deno, but hardened environments should
  review this runtime download policy.
- Only process videos you have the rights to use.

## Troubleshooting

- **YouTube sign-in / bot check**: paste a base64 Netscape cookies file into
  `YTDLP_COOKIES_B64` (or set `YTDLP_COOKIES_FILE`). The engine also retries the
  `tv_embedded`, `android`, and `web` clients in order before asking for cookies.
- **Groq 401**: verify `GROQ_API_KEY`.
- **DeepSeek 402**: add credits to the DeepSeek account.
- **Payments disabled**: set both Razorpay keys and restart the API. The Studio
  reads `/api/payments/config`.
- **Payment succeeded but downloads stay locked**: configure the Razorpay
  webhook or use the payment refresh action. Check the server logs for signature
  errors.
- **Video does not play**: confirm the API is on port 8000 and
  `NEXT_PUBLIC_API_URL` matches; range requests are supported.
- **Font missing**: install Arial Black or set `SUBTITLE_FONT`. The Docker image
  installs DejaVu Sans and sets `SUBTITLE_FONT=DejaVu Sans`.
- **Face crop stays centered**: MediaPipe could not find a confident face in that
  footage. The engine safely falls back to the center crop; force the OpenCV
  fallback with `FACE_DETECTOR_BACKEND=opencv` to compare.
- **Docker/MediaPipe warnings**: MediaPipe may print LiteRT initialization logs
  at startup. They are harmless; job processing continues.
- **Free deployment loses jobs after sleep**: Docker free tiers usually have
  ephemeral disks. Mount persistent storage or move generated media to
  S3/R2 for production.

## License

Private commercial project. All rights reserved.
