"""ClipForge AI API.

The API accepts a YouTube link, runs the engine in a background worker, exposes
live job progress, serves watermarked previews, and unlocks clean HD downloads
after a verified Razorpay payment.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import shutil
import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import parse_qs, quote, urlparse

from fastapi import (
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from .config import BACKEND_DIR, Settings
from .job_manager import JobManager
from .payments import PaymentError, RazorpayService, webhook_json
from .store import JOB_COMPLETED, JobStore

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("clipforge.api")

API_VERSION = "0.4.0"
MAX_UPLOAD_BYTES = 500 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024
ALLOWED_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv"}
YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


class CreateJobRequest(BaseModel):
    youtube_url: str = Field(min_length=10, max_length=2_048)
    language: str | None = Field(default=None, max_length=8)

    @field_validator("youtube_url")
    @classmethod
    def validate_youtube_url(cls, value: str) -> str:
        return normalize_youtube_url(value)

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        normalized = value.strip().lower()
        if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z]{2,4})?", normalized):
            raise ValueError("Language must be a code such as en or en-us.")
        return normalized


class RazorpayOrderRequest(BaseModel):
    job_id: str = Field(min_length=8, max_length=64)


class RazorpayVerifyRequest(BaseModel):
    job_id: str = Field(min_length=8, max_length=64)
    razorpay_order_id: str = Field(min_length=6, max_length=128)
    razorpay_payment_id: str = Field(min_length=6, max_length=128)
    razorpay_signature: str = Field(min_length=32, max_length=256)


def normalize_youtube_url(value: str) -> str:
    raw = value.strip()
    if not raw:
        raise ValueError("Paste a YouTube video link.")
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("The URL must start with http:// or https://.")
    host = (parsed.hostname or "").lower()
    if host not in YOUTUBE_HOSTS:
        raise ValueError("Only YouTube video links are supported.")
    path = parsed.path or "/"

    if host in {"youtu.be", "www.youtu.be"}:
        if not re.fullmatch(r"/[A-Za-z0-9_-]{6,}", path):
            raise ValueError("That does not look like a valid YouTube video link.")
    elif path.rstrip("/") == "/watch":
        video_id = parse_qs(parsed.query).get("v", [""])[0]
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,}", video_id):
            raise ValueError("That YouTube link is missing a video id.")
    elif not re.fullmatch(r"/(?:shorts|live|embed)/[A-Za-z0-9_-]{6,}/?", path):
        raise ValueError("Use a YouTube watch, Shorts, live, or embed link.")
    return raw


def _format_price(amount_paise: int, currency: str) -> str:
    if currency == "INR":
        return f"₹{amount_paise / 100:,.0f}"
    return f"{amount_paise / 100:.2f} {currency}"


def _token_from_headers(
    x_job_token: str | None,
    query_token: str | None = None,
) -> str:
    token = (x_job_token or query_token or "").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A job access token is required.",
        )
    return token


def _result_clip(job: dict[str, Any], clip_index: int) -> dict[str, Any]:
    result = job.get("result") or {}
    for clip in result.get("clips") or []:
        try:
            if int(clip.get("index")) == clip_index:
                return clip
        except (TypeError, ValueError):
            continue
    raise HTTPException(status_code=404, detail="Clip not found.")


def _job_file(job_dir: Path, relative_path: str) -> Path:
    if not relative_path:
        raise HTTPException(status_code=404, detail="File not found.")
    base = job_dir.resolve()
    path = (base / relative_path).resolve()
    if not path.is_relative_to(base):
        raise HTTPException(status_code=404, detail="File not found.")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    return path


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_env()
    store = JobStore(resolved_settings.jobs_db_path)
    manager = JobManager(store, resolved_settings)
    payments = RazorpayService(resolved_settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        resolved_settings.jobs_dir.mkdir(parents=True, exist_ok=True)
        resolved_settings.data_dir.mkdir(parents=True, exist_ok=True)
        engine.prepare_cookies_from_env()
        if payments.configured:
            logger.info("Razorpay checkout enabled (₹49 packs).")
        else:
            logger.warning(
                "Razorpay keys are missing. Free previews work, but paid unlock is disabled. "
                "Add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to backend/.env."
            )
        await manager.start()
        try:
            yield
        finally:
            await manager.stop()

    app = FastAPI(
        title="ClipForge AI API",
        description="Turn long videos into three captioned vertical clips.",
        version=API_VERSION,
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.store = store
    app.state.manager = manager
    app.state.payments = payments

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "Content-Length",
            "Content-Range",
            "Accept-Ranges",
        ],
    )

    @app.exception_handler(PaymentError)
    async def payment_error_handler(_: Request, exc: PaymentError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message},
        )

    def authorized_job(job_id: str, token: str) -> dict[str, Any]:
        job = store.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found.")
        if not store.token_matches(job, token):
            raise HTTPException(status_code=403, detail="Invalid job access token.")
        return job

    def build_job_status(job: dict[str, Any], token: str) -> dict[str, Any]:
        job_id = str(job["id"])
        paid = job.get("payment_status") == "paid"
        clips: list[dict[str, Any]] = []
        if job["status"] == JOB_COMPLETED and job.get("result"):
            encoded_token = quote(token, safe="")
            for clip in (job["result"].get("clips") or []):
                try:
                    index = int(clip["index"])
                    duration = float(clip.get("duration") or 0)
                except (KeyError, TypeError, ValueError):
                    continue
                preview_url = (
                    f"/api/jobs/{job_id}/clips/{index}/preview?token={encoded_token}"
                )
                download_url = (
                    f"/api/jobs/{job_id}/clips/{index}/download?token={encoded_token}"
                    if paid
                    else None
                )
                poster_url = (
                    f"/api/jobs/{job_id}/clips/{index}/poster?token={encoded_token}"
                    if clip.get("poster_file")
                    else None
                )
                clips.append(
                    {
                        "index": index,
                        "title": str(clip.get("title") or f"Clip {index}"),
                        "hook": str(clip.get("hook") or ""),
                        "hook_headline": str(
                            clip.get("hook_headline")
                            or clip.get("title")
                            or f"Clip {index}"
                        ),
                        "duration": round(duration, 2),
                        "virality_score": round(
                            float(clip.get("virality_score") or 0), 1
                        ),
                        "preview_url": preview_url,
                        "poster_url": poster_url,
                        "download_url": download_url,
                    }
                )
        clips.sort(key=lambda item: item["index"])

        amount_paise = int(job.get("amount_paise") or resolved_settings.price_paise)
        currency = str(job.get("currency") or resolved_settings.currency)
        return {
            "job_id": job_id,
            "status": job["status"],
            "stage": job["stage"],
            "progress": int(job["progress"]),
            "message": job["message"],
            "error": job.get("error"),
            "title": job.get("title"),
            "youtube_url": job["youtube_url"],
            "created_at": job["created_at"],
            "updated_at": job["updated_at"],
            "completed_at": job.get("completed_at"),
            "clips": clips,
            "preview_watermarked": True,
            "downloads_unlocked": paid,
            "payment": {
                "status": job.get("payment_status") or "unpaid",
                "paid": paid,
                "amount_paise": amount_paise,
                "amount_display": _format_price(amount_paise, currency),
                "currency": currency,
            },
        }

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "clipforge-api",
            "version": API_VERSION,
            "payments_configured": payments.configured,
        }

    @app.get("/api/payments/config")
    def payment_config() -> dict[str, Any]:
        return {
            "provider": "razorpay",
            "enabled": payments.configured,
            "key_id": payments.public_key_id(resolved_settings),
            "amount_paise": resolved_settings.price_paise,
            "amount_display": _format_price(
                resolved_settings.price_paise,
                resolved_settings.currency,
            ),
            "currency": resolved_settings.currency,
        }

    @app.post("/api/jobs", status_code=status.HTTP_202_ACCEPTED)
    async def create_job(payload: CreateJobRequest) -> dict[str, Any]:
        job_id = str(uuid.uuid4())
        access_token = secrets.token_urlsafe(32)
        job = store.create_job(
            job_id=job_id,
            access_token=access_token,
            youtube_url=payload.youtube_url,
            language=payload.language,
            amount_paise=resolved_settings.price_paise,
            currency=resolved_settings.currency,
        )
        await manager.enqueue(job_id)
        logger.info("Queued job %s.", job_id)
        return {
            "job_id": job_id,
            "access_token": access_token,
            "job": build_job_status(job, access_token),
        }

    @app.post("/api/jobs/upload", status_code=status.HTTP_202_ACCEPTED)
    async def create_upload_job(
        request: Request,
        file: Annotated[UploadFile, File(description="MP4, MOV, or MKV up to 500 MB")],
        language: Annotated[str | None, Form()] = None,
    ) -> dict[str, Any]:
        """Accept a direct video upload and run the normal clipping pipeline."""
        raw_name = re.split(r"[\\/]", file.filename or "")[-1].strip()
        original_name = re.sub(r"[\x00-\x1f]", "", raw_name)[:180] or "video.mp4"
        suffix = Path(original_name).suffix.lower()
        if suffix not in ALLOWED_VIDEO_SUFFIXES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Upload an MP4, MOV, or MKV file.",
            )

        normalized_language: str | None = None
        if language and language.strip():
            normalized_language = language.strip().lower()
            if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z]{2,4})?", normalized_language):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Language must be a code such as en or en-us.",
                )

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                declared_size = int(content_length)
            except ValueError:
                declared_size = 0
            if declared_size > MAX_UPLOAD_BYTES + 2 * 1024 * 1024:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="The video must be 500 MB or smaller.",
                )

        resolved_settings.jobs_dir.mkdir(parents=True, exist_ok=True)
        temp_dir = resolved_settings.jobs_dir / f".upload-{uuid.uuid4().hex}"
        temp_dir.mkdir(parents=True, exist_ok=False)
        destination = temp_dir / "source.mp4"
        total_bytes = 0
        try:
            with destination.open("wb") as output:
                while True:
                    chunk = await file.read(UPLOAD_CHUNK_BYTES)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > MAX_UPLOAD_BYTES:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail="The video must be 500 MB or smaller.",
                        )
                    output.write(chunk)

            if total_bytes == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The uploaded file is empty.",
                )

            tools = engine.locate_tools()
            try:
                metadata = await asyncio.to_thread(
                    engine.probe_media,
                    destination,
                    tools,
                )
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="That file is not a readable video.",
                ) from exc

            dimensions = engine.video_dimensions(metadata)
            duration = engine.media_duration(metadata) or 0.0
            if dimensions is None or duration <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="That file has no readable video stream.",
                )

            (temp_dir / "source.json").write_text(
                json.dumps(
                    {
                        "original_filename": original_name,
                        "size_bytes": total_bytes,
                        "duration": round(duration, 3),
                        "width": dimensions[0],
                        "height": dimensions[1],
                    }
                ),
                encoding="utf-8",
            )

            job_id = str(uuid.uuid4())
            access_token = secrets.token_urlsafe(32)
            job_dir = resolved_settings.jobs_dir / job_id
            temp_dir.rename(job_dir)
            try:
                job = store.create_job(
                    job_id=job_id,
                    access_token=access_token,
                    youtube_url=f"upload://{original_name}",
                    language=normalized_language,
                    amount_paise=resolved_settings.price_paise,
                    currency=resolved_settings.currency,
                )
            except Exception:
                shutil.rmtree(job_dir, ignore_errors=True)
                raise

            await manager.enqueue(job_id)
            logger.info(
                "Queued upload job %s (%s, %.1f MB).",
                job_id,
                original_name,
                total_bytes / (1024 * 1024),
            )
            return {
                "job_id": job_id,
                "access_token": access_token,
                "job": build_job_status(job, access_token),
            }
        finally:
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
            await file.close()

    @app.get("/api/jobs/{job_id}")
    def get_job(
        job_id: str,
        x_job_token: Annotated[str | None, Header(alias="X-Job-Token")] = None,
        token: Annotated[str | None, Query()] = None,
    ) -> dict[str, Any]:
        resolved_token = _token_from_headers(x_job_token, token)
        job = authorized_job(job_id, resolved_token)
        return build_job_status(job, resolved_token)

    @app.get("/api/jobs/{job_id}/clips/{clip_index}/preview")
    def get_preview(
        job_id: str,
        clip_index: int,
        x_job_token: Annotated[str | None, Header(alias="X-Job-Token")] = None,
        token: Annotated[str | None, Query()] = None,
    ) -> FileResponse:
        resolved_token = _token_from_headers(x_job_token, token)
        job = authorized_job(job_id, resolved_token)
        if job["status"] != JOB_COMPLETED:
            raise HTTPException(status_code=409, detail="Previews are not ready yet.")
        clip = _result_clip(job, clip_index)
        job_dir = resolved_settings.jobs_dir / job_id
        path = _job_file(job_dir, str(clip.get("preview_file") or ""))
        return FileResponse(
            path,
            media_type="video/mp4",
            headers={
                "Cache-Control": "private, max-age=300",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/api/jobs/{job_id}/clips/{clip_index}/poster")
    def get_preview_poster(
        job_id: str,
        clip_index: int,
        x_job_token: Annotated[str | None, Header(alias="X-Job-Token")] = None,
        token: Annotated[str | None, Query()] = None,
    ) -> FileResponse:
        resolved_token = _token_from_headers(x_job_token, token)
        job = authorized_job(job_id, resolved_token)
        if job["status"] != JOB_COMPLETED:
            raise HTTPException(status_code=409, detail="Previews are not ready yet.")
        clip = _result_clip(job, clip_index)
        job_dir = resolved_settings.jobs_dir / job_id
        path = _job_file(job_dir, str(clip.get("poster_file") or ""))
        return FileResponse(
            path,
            media_type="image/jpeg",
            headers={
                "Cache-Control": "private, max-age=300",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.get("/api/jobs/{job_id}/clips/{clip_index}/download")
    def download_clip(
        job_id: str,
        clip_index: int,
        x_job_token: Annotated[str | None, Header(alias="X-Job-Token")] = None,
        token: Annotated[str | None, Query()] = None,
    ) -> FileResponse:
        resolved_token = _token_from_headers(x_job_token, token)
        job = authorized_job(job_id, resolved_token)
        if job["status"] != JOB_COMPLETED:
            raise HTTPException(status_code=409, detail="This pack is not ready yet.")
        if job.get("payment_status") != "paid":
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Pay {_format_price(resolved_settings.price_paise, resolved_settings.currency)} "
                    "to unlock clean HD downloads."
                ),
            )
        clip = _result_clip(job, clip_index)
        job_dir = resolved_settings.jobs_dir / job_id
        path = _job_file(job_dir, str(clip.get("clean_file") or ""))
        return FileResponse(
            path,
            media_type="video/mp4",
            filename=str(clip.get("clean_filename") or "clipforge-reel.mp4"),
            headers={
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @app.post("/api/payments/razorpay/order")
    async def create_razorpay_order(
        payload: RazorpayOrderRequest,
        x_job_token: Annotated[str | None, Header(alias="X-Job-Token")] = None,
    ) -> dict[str, Any]:
        token = _token_from_headers(x_job_token)
        job = authorized_job(payload.job_id, token)
        if job["status"] != JOB_COMPLETED:
            raise HTTPException(status_code=409, detail="Your clips are not ready yet.")
        if job.get("payment_status") == "paid":
            raise HTTPException(status_code=409, detail="This pack is already unlocked.")
        if not payments.configured:
            raise HTTPException(
                status_code=503,
                detail="Razorpay is not configured on this server yet.",
            )

        order_id = job.get("razorpay_order_id")
        if not order_id:
            order = await asyncio.to_thread(
                payments.create_order,
                job_id=str(job["id"]),
                amount_paise=int(job["amount_paise"]),
                currency=str(job["currency"]),
            )
            order_id = str(order["id"])
            store.set_razorpay_order(str(job["id"]), order_id)

        return {
            "provider": "razorpay",
            "job_id": job["id"],
            "key_id": payments.public_key_id(resolved_settings),
            "order_id": order_id,
            "amount": int(job["amount_paise"]),
            "currency": str(job["currency"]),
            "name": "ClipForge AI",
            "description": "Unlock 3 clean HD Reels",
            "theme_color": "#ccff55",
        }

    @app.post("/api/payments/razorpay/verify")
    async def verify_razorpay_payment(
        payload: RazorpayVerifyRequest,
        x_job_token: Annotated[str | None, Header(alias="X-Job-Token")] = None,
    ) -> dict[str, Any]:
        token = _token_from_headers(x_job_token)
        job = authorized_job(payload.job_id, token)
        if job.get("payment_status") == "paid":
            return build_job_status(job, token)
        if job["status"] != JOB_COMPLETED:
            raise HTTPException(status_code=409, detail="Your clips are not ready yet.")
        if not payments.configured:
            raise HTTPException(
                status_code=503,
                detail="Razorpay is not configured on this server yet.",
            )
        expected_order = job.get("razorpay_order_id")
        if not expected_order or expected_order != payload.razorpay_order_id:
            raise HTTPException(
                status_code=400,
                detail="This payment does not belong to the current checkout.",
            )
        if not payments.verify_checkout_signature(
            order_id=payload.razorpay_order_id,
            payment_id=payload.razorpay_payment_id,
            signature=payload.razorpay_signature,
        ):
            raise HTTPException(status_code=400, detail="Payment signature verification failed.")

        payment = await asyncio.to_thread(
            payments.fetch_payment,
            payload.razorpay_payment_id,
        )
        if payment.get("order_id") != payload.razorpay_order_id:
            raise HTTPException(status_code=400, detail="Payment/order mismatch.")
        if int(payment.get("amount") or 0) != int(job["amount_paise"]):
            raise HTTPException(status_code=400, detail="Payment amount does not match the pack.")
        if str(payment.get("currency") or "").upper() != str(job["currency"]).upper():
            raise HTTPException(status_code=400, detail="Payment currency does not match.")

        payment_state = str(payment.get("status") or "")
        if payment_state == "authorized":
            captured = await asyncio.to_thread(
                payments.capture_payment,
                payment_id=payload.razorpay_payment_id,
                amount_paise=int(job["amount_paise"]),
                currency=str(job["currency"]),
            )
            payment_state = str(captured.get("status") or "")
        if payment_state != "captured":
            raise HTTPException(
                status_code=402,
                detail=f"Payment is not captured yet (status: {payment_state or 'unknown'}).",
            )

        updated_job = store.mark_paid(
            str(job["id"]),
            order_id=payload.razorpay_order_id,
            payment_id=payload.razorpay_payment_id,
            amount_paise=int(payment["amount"]),
            currency=str(payment["currency"]),
        )
        if updated_job is None:
            raise HTTPException(status_code=404, detail="Job not found.")
        logger.info("Job %s unlocked after verified Razorpay payment.", job["id"])
        return build_job_status(updated_job, token)

    @app.post("/api/payments/razorpay/webhook")
    async def razorpay_webhook(request: Request) -> dict[str, str]:
        raw_body = await request.body()
        signature = request.headers.get("X-Razorpay-Signature", "")
        if not signature:
            raise HTTPException(status_code=400, detail="Missing webhook signature.")
        if not payments.verify_webhook_signature(
            raw_body=raw_body,
            signature=signature,
        ):
            raise HTTPException(status_code=400, detail="Invalid webhook signature.")

        body = webhook_json(raw_body)
        parsed = payments.parse_webhook_payment(body)
        if not parsed:
            return {"status": "ignored"}
        order_id = str(parsed.get("order_id") or "")
        payment_id = str(parsed.get("payment_id") or "")
        payment_state = str(parsed.get("status") or "")
        if not order_id or not payment_id or payment_state != "captured":
            return {"status": "ignored"}

        job = store.get_job_by_razorpay_order(order_id)
        if job is None:
            logger.warning("Razorpay webhook referenced an unknown order %s.", order_id)
            return {"status": "ignored"}
        try:
            amount_paise = int(parsed.get("amount_paise") or 0)
        except (TypeError, ValueError):
            amount_paise = 0
        currency = str(parsed.get("currency") or "")
        if (
            amount_paise != int(job["amount_paise"])
            or currency.upper() != str(job["currency"]).upper()
        ):
            logger.warning("Razorpay webhook amount mismatch for job %s.", job["id"])
            return {"status": "ignored"}

        updated_job = store.mark_paid(
            str(job["id"]),
            order_id=order_id,
            payment_id=payment_id,
            amount_paise=amount_paise,
            currency=currency,
        )
        if updated_job:
            logger.info("Job %s unlocked via Razorpay webhook.", job["id"])
        return {"status": "ok"}

    return app


app = create_app()
