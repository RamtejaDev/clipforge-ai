# ClipForge AI — frontend

Next.js 16 + React 19 + Tailwind CSS 4.

## Run locally

```bash
npm install
npm run dev
```

Open:

- http://localhost:3000 — marketing landing page
- http://localhost:3000/studio — the working job + preview + payment flow

The API defaults to `http://localhost:8000`. Copy `.env.local.example` to
`.env.local` if your API lives elsewhere.

## Studio flow

- Paste a YouTube watch, Shorts, live, or `youtu.be` link.
- The job id and per-job access token are kept in `localStorage`, so refreshing
  restores progress.
- Progress is polled from `GET /api/jobs/{job_id}`.
- Free previews stream from the API with a subtle watermark.
- Each clip exposes DeepSeek's punchy hook headline alongside the longer title.
- Progress includes active-speaker tracking before the render stage.
- Razorpay Checkout opens from the server-created order.
- After server-side signature verification, clean MP4 download buttons appear.

Razorpay keys belong only in `backend/.env`; never put the key secret in a
`NEXT_PUBLIC_*` variable.
