"""Hugging Face Spaces entrypoint for the Gradio SDK.

Gradio cannot host a FastAPI application directly, so this follows the
supported arrangement: FastAPI remains the host app (keeping every ``/api/*``
route from ``app.main`` intact) and a small Gradio status page is mounted at the
root. Mounting at ``/`` also gives the Hugging Face/ZeroGPU runtime the
``/config`` and root HTML it expects.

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

try:
    import spaces
except ImportError:
    # Local development and CPU-only runtimes do not ship the ZeroGPU package.
    class _SpacesShim:
        @staticmethod
        def GPU(*args, **kwargs):
            def decorator(fn):
                return fn

            return decorator

    spaces = _SpacesShim()

import gradio as gr
import uvicorn

from app.main import app as fastapi_app

PORT = int(os.getenv("GRADIO_SERVER_PORT") or os.getenv("PORT") or "7860")


@spaces.GPU(duration=60)
def zerogpu_probe() -> str:
    """Satisfy the ZeroGPU startup scan; the API itself runs on CPU."""
    return "ClipForge AI API is running. Use /api/health for the machine-readable check."


with gr.Blocks(title="ClipForge AI API") as demo:
    gr.Markdown(
        "# ClipForge AI API\n"
        "The processing backend is running. Paste a YouTube link in the "
        "[ClipForge AI Studio](https://clipforge-ai-plum.vercel.app/studio) "
        "to generate three vertical Reels."
    )
    gr.Markdown(
        "- **Health:** [`/api/health`](/api/health)\n"
        "- **Interactive API docs:** [`/docs`](/docs)\n\n"
        "Free previews are watermarked. A verified Razorpay payment unlocks "
        "the clean 1080 × 1920 downloads."
    )
    with gr.Row():
        probe_button = gr.Button("Check API status")
        probe_output = gr.Markdown("Ready.")
    probe_button.click(zerogpu_probe, outputs=probe_output)


app = gr.mount_gradio_app(
    fastapi_app,
    demo,
    path="/",
    server_name="0.0.0.0",
    server_port=PORT,
    ssr_mode=False,
)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT)
