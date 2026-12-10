"""Hugging Face Spaces entrypoint for the Gradio SDK.

Gradio cannot host a FastAPI application directly, so this follows the
supported arrangement: FastAPI remains the host app (keeping every ``/api/*``
route from ``app.main`` intact) and a small Gradio status page is mounted at
``/gradio``. The root URL serves a lightweight 200 status page, which also keeps
platform health checks happy.

The Space listens on ``7860`` by default. Hugging Face sets
``GRADIO_SERVER_PORT``; Render-style deployments can set ``PORT``.
"""

from __future__ import annotations

import os

# This must happen before app.main imports Settings, otherwise the CORS list is
# frozen without the production frontend origin.
VERCEL_ORIGIN = "https://clipforge-ai-plum.vercel.app"
_origins = [
    origin.strip()
    for origin in (os.getenv("CORS_ORIGINS") or "").split(",")
    if origin.strip()
]
if VERCEL_ORIGIN not in _origins:
    _origins.append(VERCEL_ORIGIN)
os.environ["CORS_ORIGINS"] = ",".join(_origins)

# Hugging Face enables Gradio SSR in some Space runtimes. SSR starts a Node
# proxy on 7860, which would collide with the Uvicorn server below. This app
# does not need SSR, so keep Gradio client-side and let Uvicorn own the port.
os.environ["GRADIO_SSR_MODE"] = "False"

import gradio as gr
import uvicorn
from fastapi.responses import HTMLResponse

from app.main import app as fastapi_app

PORT = int(os.getenv("GRADIO_SERVER_PORT") or os.getenv("PORT") or "7860")

ROOT_HTML = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>ClipForge AI API</title>
  </head>
  <body style="margin:0;background:#06070a;color:#f5f5ef;font-family:system-ui,sans-serif">
    <main style="max-width:720px;margin:0 auto;padding:64px 24px">
      <p style="color:#ccff55;font-size:12px;letter-spacing:.18em;text-transform:uppercase">ClipForge AI</p>
      <h1 style="font-size:42px;line-height:1.05;margin:16px 0">Processing API is running.</h1>
      <p style="color:#a1a1aa;line-height:1.7">
        Paste a YouTube link in the Studio to generate three vertical Reels.
        Free previews are watermarked; a verified Razorpay payment unlocks the
        clean 1080 × 1920 downloads.
      </p>
      <p style="margin-top:28px">
        <a style="color:#0a0c05;background:#ccff55;padding:10px 16px;border-radius:999px;text-decoration:none;font-weight:700" href="/gradio/">Status page</a>
        <a style="color:#ccff55;margin-left:16px" href="/docs">API docs</a>
        <a style="color:#ccff55;margin-left:16px" href="/api/health">Health</a>
      </p>
    </main>
  </body>
</html>"""

with gr.Blocks(title="ClipForge AI API") as demo:
    gr.Markdown(
        "# ClipForge AI API\n"
        "The processing backend is running. Paste a YouTube link in the "
        "[ClipForge AI Studio](https://clipforge-ai-plum.vercel.app/studio) "
        "to generate three vertical Reels."
    )
    gr.Markdown(
        "- **Health:** [`/api/health`](/api/health)\n"
        "- **Interactive API docs:** [`/docs`](/docs)\n"
        "- **Gradio status page:** `/gradio`\n\n"
        "Free previews are watermarked. A verified Razorpay payment unlocks "
        "the clean 1080 × 1920 downloads."
    )


@fastapi_app.get("/", include_in_schema=False)
def _root() -> HTMLResponse:
    return HTMLResponse(ROOT_HTML)


app = gr.mount_gradio_app(
    fastapi_app,
    demo,
    path="/gradio",
    server_name="0.0.0.0",
    server_port=PORT,
    ssr_mode=False,
)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT)
