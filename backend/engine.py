#!/usr/bin/env python3
"""ClipForge AI standalone engine.

Pipeline:
  1. Fetch a YouTube video (max 720p) with yt-dlp.
  2. Extract mono speech audio and transcribe it with Groq Whisper
     (whisper-large-v3) using word-level timestamps.
  3. Ask DeepSeek to choose complete viral story arcs and 4-5 word headlines.
  4. Track the active speaker with MediaPipe/OpenCV and build a smoothed 9:16
     crop path.
  5. Render with FFmpeg + libass: a stable face-derived crop, vignette,
     phrase captions, and a top hook-title banner.

Usage:
    python engine.py "https://www.youtube.com/watch?v=..."
    python engine.py "https://youtu.be/..." --num-clips 3 --clip-seconds 60

Requires GROQ_API_KEY and DEEPSEEK_API_KEY in backend/.env.
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import logging
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import tempfile
import time
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

try:
    import cv2
except ImportError:  # pragma: no cover - OpenCV is installed in normal deployments.
    cv2 = None  # type: ignore[assignment]

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

VERSION = "0.2.0"
DEFAULT_OUTPUT_ROOT = BACKEND_DIR / "outputs"
FACE_MODEL_PATH = (
    BACKEND_DIR / "assets" / "models" / "blaze_face_full_range.tflite"
)
FONT_ASSETS_DIR = BACKEND_DIR / "assets" / "fonts"
VIGNETTE_PATH = (
    BACKEND_DIR / "assets" / "overlays" / "vignette_1080x1920.png"
)
TELUGU_SCRIPT_RE = re.compile(r"[ఀ-౿]")
AUDIO_CHUNK_SECONDS = 2_500.0
MAX_GROQ_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_TRANSCRIPT_CHARS_PER_REQUEST = 100_000
FALLBACK_HOOK_HEADLINE = "This Moment Changes Everything"
DEFAULT_COOKIES_PATH = Path("/tmp/yt_cookies.txt")
MAX_COOKIES_BYTES = 5 * 1024 * 1024
YOUTUBE_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
# Try clients one at a time. Some yt-dlp builds abort the whole extraction when
# the Web client fails alongside other clients, so a combined list is not a
# reliable fallback. This still covers tv_embedded, android, and web in order.
YOUTUBE_PLAYER_CLIENTS: tuple[tuple[str, ...], ...] = (
    ("tv_embedded",),
    ("android",),
    ("web",),
)

logger = logging.getLogger("clipforge.engine")

ProgressCallback = Callable[[int, str, str], None]


def _report_progress(
    callback: ProgressCallback | None,
    percent: float,
    stage: str,
    message: str,
) -> None:
    if callback is None:
        return
    try:
        callback(max(0, min(100, round(percent))), stage, message)
    except Exception:
        logger.exception("Progress callback raised; continuing the pipeline.")


class EngineError(RuntimeError):
    """A user-facing pipeline failure."""


@dataclass
class Word:
    text: str
    start: float
    end: float


@dataclass
class Transcript:
    text: str
    language: str | None
    duration: float
    words: list[Word]
    segments: list[dict[str, Any]]
    fallback_word_timestamps: bool = False
    chunk_count: int = 1


@dataclass
class VideoInfo:
    video_id: str
    title: str
    duration: float | None
    uploader: str | None
    webpage_url: str


@dataclass
class AudioChunk:
    path: Path
    offset: float
    index: int


@dataclass
class ClipCandidate:
    title: str
    start: float
    end: float
    hook: str
    reason: str
    virality_score: float
    rank: int = 0
    hook_headline: str = ""

    @property
    def duration(self) -> float:
        return self.end - self.start

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "title": self.title,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "duration": round(self.duration, 3),
            "hook": self.hook,
            "hook_headline": self.hook_headline,
            "reason": self.reason,
            "virality_score": round(self.virality_score, 1),
        }


@dataclass(frozen=True)
class FaceBox:
    x: float
    y: float
    width: float
    height: float
    confidence: float

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2

    @property
    def center_y(self) -> float:
        return self.y + self.height / 2


@dataclass
class CropPlan:
    crop_width: int
    crop_height: int
    x: int
    y: int
    method: str
    sampled_frames: int = 0
    detected_frames: int = 0

    def summary(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "crop_width": self.crop_width,
            "crop_height": self.crop_height,
            "x": self.x,
            "y": self.y,
            "stable": True,
            "sampled_frames": self.sampled_frames,
            "detected_frames": self.detected_frames,
        }


@dataclass(frozen=True)
class SubtitleStyle:
    font: str
    font_size: int
    active_color: str
    max_words: int
    max_chars: int
    max_seconds: float
    telugu_font: str = "Noto Sans Telugu"

    @classmethod
    def from_env(
        cls,
        font_override: str | None = None,
        font_size_override: int | None = None,
    ) -> SubtitleStyle:
        font = (font_override or os.getenv("SUBTITLE_FONT", "Arial Black")).strip()
        font = font.replace(",", " ").strip() or "Arial Black"
        telugu_font = (
            os.getenv("SUBTITLE_TELUGU_FONT") or "Noto Sans Telugu"
        ).strip()
        telugu_font = telugu_font.replace(",", " ").strip() or "Noto Sans Telugu"

        size = (
            max(24, min(200, font_size_override))
            if font_size_override is not None
            else _env_int("SUBTITLE_FONT_SIZE", 88, 24, 200)
        )
        active_color = os.getenv("SUBTITLE_ACTIVE_COLOR", "00FFEF").strip().lstrip("#")
        if not re.fullmatch(r"[0-9A-Fa-f]{6}", active_color):
            logger.warning("Invalid SUBTITLE_ACTIVE_COLOR; using 00FFEF.")
            active_color = "00FFEF"

        return cls(
            font=font,
            font_size=size,
            active_color=active_color.upper(),
            max_words=_env_int("SUBTITLE_MAX_WORDS", 4, 1, 8),
            max_chars=_env_int("SUBTITLE_MAX_CHARS", 22, 6, 60),
            max_seconds=_env_float("SUBTITLE_MAX_SECONDS", 3.2, 0.8, 10.0),
            telugu_font=telugu_font,
        )


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("Invalid %s; using %s.", name, default)
        return default
    return max(minimum, min(maximum, value))


def _env_float(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        logger.warning("Invalid %s; using %s.", name, default)
        return default
    return max(minimum, min(maximum, value))


def _configure_logging(debug: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
        force=True,
    )


def _slugify(text: str, max_length: int = 48, fallback: str = "video") -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    slug = slug[:max_length].strip("-")
    return slug or fallback


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _format_clock(seconds: float, decimals: int = 1) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    width = 3 + decimals if decimals else 2
    if hours:
        return f"{hours:d}:{minutes:02d}:{secs:0{width}.{decimals}f}"
    return f"{minutes:02d}:{secs:0{width}.{decimals}f}"


def _clean_api_error(response: requests.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        text = response.text.strip().replace("\n", " ")
        return text[:800] or f"HTTP {response.status_code}"
    error = data.get("error", data)
    if isinstance(error, dict):
        message = error.get("message") or error.get("detail") or json.dumps(error)
    else:
        message = str(error)
    return str(message)[:800]


def _retry_delay(attempt: int, response: requests.Response | None = None) -> float:
    if response is not None:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(180.0, max(1.0, float(retry_after)))
            except ValueError:
                pass
    return min(90.0, (2 ** attempt) + random.uniform(0.2, 1.0))


# ---------------------------------------------------------------------------
# External tools and media probing
# ---------------------------------------------------------------------------


@dataclass
class Tools:
    ffmpeg: str
    ffprobe: str


def locate_tools() -> Tools:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    missing: list[str] = []
    if not ffmpeg:
        missing.append("ffmpeg")
    if not ffprobe:
        missing.append("ffprobe")
    if importlib.util.find_spec("yt_dlp") is None:
        missing.append("yt-dlp (pip package)")
    if missing:
        raise EngineError(
            "Missing required tools: "
            + ", ".join(missing)
            + ". Install them, then run `python -m pip install -r requirements.txt`."
        )
    return Tools(ffmpeg=ffmpeg, ffprobe=ffprobe)  # type: ignore[arg-type]


def run_command(
    cmd: Sequence[str | Path],
    *,
    cwd: Path | None = None,
    timeout: int = 1800,
    description: str = "Command",
) -> subprocess.CompletedProcess[str]:
    printable = " ".join(str(part) for part in cmd)
    logger.debug("Running: %s", printable)
    try:
        result = subprocess.run(
            [str(part) for part in cmd],
            check=False,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise EngineError(f"{description} could not start: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise EngineError(f"{description} timed out after {timeout}s.") from exc

    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        stdout = (result.stdout or "").strip()
        detail = stderr or stdout or "no error output"
        tail = "\n".join(detail.splitlines()[-18:])
        raise EngineError(f"{description} failed (exit {result.returncode}):\n{tail}")
    return result


def probe_media(path: Path, tools: Tools) -> dict[str, Any]:
    result = run_command(
        [
            tools.ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        timeout=120,
        description="FFprobe",
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise EngineError("FFprobe returned invalid JSON.") from exc


def media_duration(metadata: dict[str, Any]) -> float:
    try:
        duration = float(metadata.get("format", {}).get("duration", 0))
        if duration > 0:
            return duration
    except (TypeError, ValueError):
        pass
    durations: list[float] = []
    for stream in metadata.get("streams", []):
        try:
            durations.append(float(stream.get("duration", 0)))
        except (TypeError, ValueError):
            continue
    return max(durations, default=0.0)


def video_dimensions(metadata: dict[str, Any]) -> tuple[int, int] | None:
    for stream in metadata.get("streams", []):
        if stream.get("codec_type") == "video":
            width = int(stream.get("width") or 0)
            height = int(stream.get("height") or 0)
            if width > 0 and height > 0:
                return width, height
    return None


def _has_stream(metadata: dict[str, Any], kind: str) -> bool:
    return any(stream.get("codec_type") == kind for stream in metadata.get("streams", []))


# ---------------------------------------------------------------------------
# Active-speaker reframing
# ---------------------------------------------------------------------------


class ActiveSpeakerDetector:
    """MediaPipe Tasks face detector with an OpenCV Haar fallback."""

    def __init__(
        self,
        *,
        method: str,
        mp_module: Any = None,
        mp_detector: Any = None,
        haar_cascade: Any = None,
    ) -> None:
        self.method = method
        self._mp = mp_module
        self._mp_detector = mp_detector
        self._haar = haar_cascade

    @classmethod
    def create(cls, preferred_backend: str = "auto") -> ActiveSpeakerDetector:
        if cv2 is None:
            raise EngineError("OpenCV is not installed; smart cropping is unavailable.")

        backend = (
            preferred_backend
            or os.getenv("FACE_DETECTOR_BACKEND")
            or "auto"
        ).strip().lower()
        if backend not in {"auto", "mediapipe", "opencv"}:
            raise EngineError("FACE_DETECTOR_BACKEND must be auto, mediapipe, or opencv.")

        if backend in {"auto", "mediapipe"}:
            try:
                os.environ.setdefault("GLOG_minloglevel", "2")
                os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
                import mediapipe as mp
                from mediapipe.tasks.python import vision

                configured_model = (
                    os.getenv("MEDIAPIPE_FACE_MODEL_PATH") or ""
                ).strip()
                model_path = (
                    Path(configured_model).expanduser()
                    if configured_model
                    else FACE_MODEL_PATH
                )
                if configured_model and not model_path.is_absolute():
                    model_path = BACKEND_DIR / model_path
                if not model_path.is_file():
                    raise EngineError(
                        f"MediaPipe face model not found at {model_path}."
                    )
                confidence = _env_float(
                    "FACE_DETECTION_CONFIDENCE", 0.5, 0.15, 0.95
                )
                options = vision.FaceDetectorOptions(
                    base_options=mp.tasks.BaseOptions(
                        model_asset_path=str(model_path)
                    ),
                    running_mode=vision.RunningMode.IMAGE,
                    min_detection_confidence=confidence,
                )
                detector = vision.FaceDetector.create_from_options(options)
                logger.info("Face tracking: MediaPipe BlazeFace.")
                return cls(
                    method="mediapipe",
                    mp_module=mp,
                    mp_detector=detector,
                )
            except Exception as exc:
                if backend == "mediapipe":
                    raise EngineError(
                        f"Could not initialize MediaPipe face detection: {exc}"
                    ) from exc
                logger.warning(
                    "MediaPipe face detection unavailable (%s); using OpenCV Haar.",
                    exc,
                )

        cascade_path = (
            Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        )
        cascade = cv2.CascadeClassifier(str(cascade_path))
        if cascade.empty():
            raise EngineError("OpenCV face detector model could not be loaded.")
        logger.info("Face tracking: OpenCV Haar cascade.")
        return cls(method="opencv-haar", haar_cascade=cascade)

    def detect(self, frame: Any) -> list[FaceBox]:
        if self._mp_detector is not None and self._mp is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = self._mp.Image(
                image_format=self._mp.ImageFormat.SRGB,
                data=rgb,
            )
            result = self._mp_detector.detect(image)
            faces: list[FaceBox] = []
            for detection in result.detections:
                box = detection.bounding_box
                score = (
                    float(detection.categories[0].score)
                    if detection.categories
                    else 0.5
                )
                faces.append(
                    FaceBox(
                        x=float(box.origin_x),
                        y=float(box.origin_y),
                        width=float(box.width),
                        height=float(box.height),
                        confidence=score,
                    )
                )
            return faces

        if self._haar is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            min_face = max(28, int(frame.shape[0] * 0.08))
            rectangles = self._haar.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(min_face, min_face),
            )
            return [
                FaceBox(
                    x=float(x),
                    y=float(y),
                    width=float(width),
                    height=float(height),
                    confidence=0.6,
                )
                for x, y, width, height in rectangles
            ]
        return []

    def close(self) -> None:
        if self._mp_detector is not None:
            try:
                self._mp_detector.close()
            except Exception:
                logger.debug("MediaPipe detector close failed.", exc_info=True)
            self._mp_detector = None


def _even(value: float, minimum: int = 2) -> int:
    return max(minimum, round(value / 2.0) * 2)


def _clamp_even_origin(value: float, max_origin: int) -> int:
    ceiling = max(0, max_origin - (max_origin % 2))
    return max(0, min(ceiling, int(value // 2) * 2))


def _target_crop_geometry(width: int, height: int) -> tuple[int, int, bool, bool]:
    target_ratio = 9.0 / 16.0
    if width / height >= target_ratio:
        crop_height = max(2, height - height % 2)
        crop_width = min(width - width % 2, _even(crop_height * target_ratio))
        return crop_width, crop_height, width - crop_width >= 4, False

    crop_width = max(2, width - width % 2)
    crop_height = min(height - height % 2, _even(crop_width / target_ratio))
    return crop_width, crop_height, False, height - crop_height >= 4


def _centered_crop_plan(width: int, height: int) -> CropPlan:
    crop_width, crop_height, _, _ = _target_crop_geometry(width, height)
    x = _clamp_even_origin((width - crop_width) / 2.0, width - crop_width)
    y = _clamp_even_origin((height - crop_height) / 2.0, height - crop_height)
    return CropPlan(
        crop_width=crop_width,
        crop_height=crop_height,
        x=x,
        y=y,
        method="center",
    )


def _pick_active_face(
    faces: Sequence[FaceBox],
    previous_center: tuple[float, float] | None,
    width: int,
    height: int,
) -> FaceBox | None:
    if not faces:
        return None
    best: FaceBox | None = None
    best_score = -1.0
    for face in faces:
        area_ratio = max(
            0.0,
            min(1.0, (face.width * face.height) / max(1.0, width * height)),
        )
        if previous_center is None:
            proximity = 0.75
        else:
            distance = math.hypot(
                face.center_x - previous_center[0],
                face.center_y - previous_center[1],
            ) / max(1.0, math.hypot(width, height))
            proximity = max(0.0, 1.0 - distance / 0.45)
        score = (
            max(0.05, face.confidence)
            * (0.55 + 0.45 * min(1.0, area_ratio * 10.0))
            * (0.55 + 0.45 * proximity)
        )
        if score > best_score:
            best_score = score
            best = face
    return best


def analyze_active_speaker(
    *,
    source: Path,
    clip: ClipCandidate,
    source_width: int,
    source_height: int,
    detector: ActiveSpeakerDetector,
    sample_seconds: float = 0.4,
    window_seconds: float = 2.0,
) -> CropPlan:
    """Choose one stable crop from face positions smoothed over 2-second windows."""
    if cv2 is None:
        return _centered_crop_plan(source_width, source_height)

    crop_width, crop_height, dynamic_x, dynamic_y = _target_crop_geometry(
        source_width,
        source_height,
    )
    if not dynamic_x and not dynamic_y:
        return _centered_crop_plan(source_width, source_height)

    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        raise EngineError("OpenCV could not open the video for face tracking.")

    fps = float(capture.get(cv2.CAP_PROP_FPS) or 30.0)
    sample_seconds = max(0.2, sample_seconds)
    window_seconds = max(0.5, window_seconds)
    samples_by_window: dict[int, list[tuple[float, float]]] = {}
    sampled_frames = 0
    detected_frames = 0
    previous_face_center: tuple[float, float] | None = None

    try:
        capture.set(cv2.CAP_PROP_POS_MSEC, clip.start * 1000.0)
        base_time = float(capture.get(cv2.CAP_PROP_POS_MSEC) or 0.0) / 1000.0
        if base_time <= 0 or base_time > clip.end:
            base_time = clip.start

        next_sample_time = clip.start
        frame_index = 0
        while True:
            if not capture.grab():
                break
            frame_time = base_time + frame_index / fps
            frame_index += 1
            if frame_time < clip.start - 0.05:
                continue
            if frame_time > clip.end:
                break
            if frame_time + 1e-6 < next_sample_time:
                continue

            retrieved, frame = capture.retrieve()
            if not retrieved:
                continue
            sampled_frames += 1
            faces = detector.detect(frame)
            face = _pick_active_face(
                faces,
                previous_face_center,
                source_width,
                source_height,
            )
            if face is not None:
                detected_frames += 1
                previous_face_center = (face.center_x, face.center_y)
                window_index = int(
                    max(0.0, frame_time - clip.start) // window_seconds
                )
                samples_by_window.setdefault(window_index, []).append(
                    (face.center_x, face.center_y)
                )
            next_sample_time += sample_seconds
    finally:
        capture.release()

    if not samples_by_window:
        plan = _centered_crop_plan(source_width, source_height)
        plan.method = "center-fallback"
        plan.sampled_frames = sampled_frames
        plan.detected_frames = detected_frames
        return plan

    window_centers = [
        (
            statistics.median(center_x for center_x, _ in samples),
            statistics.median(center_y for _, center_y in samples),
        )
        for samples in samples_by_window.values()
        if samples
    ]
    if not window_centers:
        return _centered_crop_plan(source_width, source_height)

    center_x = statistics.median(center[0] for center in window_centers)
    center_y = statistics.median(center[1] for center in window_centers)
    origin_x = (
        _clamp_even_origin(center_x - crop_width / 2.0, source_width - crop_width)
        if dynamic_x
        else _clamp_even_origin(
            (source_width - crop_width) / 2.0,
            source_width - crop_width,
        )
    )
    origin_y = (
        _clamp_even_origin(center_y - crop_height / 2.0, source_height - crop_height)
        if dynamic_y
        else _clamp_even_origin(
            (source_height - crop_height) / 2.0,
            source_height - crop_height,
        )
    )

    return CropPlan(
        crop_width=crop_width,
        crop_height=crop_height,
        x=origin_x,
        y=origin_y,
        method=detector.method,
        sampled_frames=sampled_frames,
        detected_frames=detected_frames,
    )


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------


class _DownloadProgress:
    def __init__(self, progress_callback: ProgressCallback | None = None) -> None:
        self._last_bucket = -1
        self._last_log = 0.0
        self._progress_callback = progress_callback

    def hook(self, event: dict[str, Any]) -> None:
        status = event.get("status")
        if status == "downloading":
            total = event.get("total_bytes") or event.get("total_bytes_estimate") or 0
            downloaded = event.get("downloaded_bytes") or 0
            if total:
                percent = min(100.0, downloaded / total * 100.0)
                bucket = int(percent // 10) * 10
                now = time.monotonic()
                if bucket > self._last_bucket or now - self._last_log > 8:
                    logger.info(
                        "Downloading video... %5.1f%% (%s / %s)",
                        percent,
                        _format_bytes(int(downloaded)),
                        _format_bytes(int(total)),
                    )
                    _report_progress(
                        self._progress_callback,
                        10 + percent * 0.25,
                        "downloading",
                        f"Downloading source video... {percent:.0f}%",
                    )
                    self._last_bucket = bucket
                    self._last_log = now
        elif status == "finished":
            logger.info("Video download finished; post-processing...")
            _report_progress(
                self._progress_callback,
                35,
                "downloading",
                "Download complete. Preparing audio...",
            )
        elif status == "error":
            logger.debug("yt-dlp reported a download error event.")


def _ytdlp_options(
    cookies_file: Path | None,
    player_client: Sequence[str] | None = None,
) -> dict[str, Any]:
    clients = list(player_client or YOUTUBE_PLAYER_CLIENTS[0])
    options: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "extractor_retries": 3,
        "http_headers": {
            "User-Agent": YOUTUBE_USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9",
        },
        # The Web client is PO-token aware; yt-dlp automatically uses a PO token
        # when one is available. Cookies are preferred when supplied, but public
        # links often work without them.
        "extractor_args": {
            "youtube": {
                "player_client": clients,
            }
        },
    }
    if cookies_file:
        options["cookiefile"] = str(cookies_file)

    # Newer yt-dlp builds need a JavaScript runtime for YouTube signature
    # challenges. Deno is upstream's default; enable Node/Bun when Deno is not
    # installed locally. The Docker image installs Deno.
    runtime = (os.getenv("YTDLP_JS_RUNTIME") or "").strip().lower()
    if not runtime:
        for candidate in ("deno", "node", "bun"):
            if shutil.which(candidate):
                runtime = candidate
                break
    if runtime:
        options["js_runtimes"] = {runtime: {}}
        remote_components = (
            os.getenv("YTDLP_REMOTE_COMPONENTS") or "ejs:github"
        ).strip()
        if remote_components:
            options["remote_components"] = [
                item.strip()
                for item in remote_components.split(",")
                if item.strip()
            ]
    return options


def _download_error_message(exc: Exception) -> str:
    message = str(exc)
    hints: list[str] = []
    if any(token in message.lower() for token in ("sign in", "bot", "login", "cookies")):
        hints.append(
            "YouTube may be requiring authentication. Export a Netscape cookies.txt "
            "file and set YTDLP_COOKIES_FILE, or base64-encode it into "
            "YTDLP_COOKIES_B64 (decoded to /tmp/yt_cookies.txt)."
        )
    if "ffmpeg" in message.lower():
        hints.append("Make sure ffmpeg/ffprobe are on PATH.")
    suffix = ("\nHint: " + " ".join(hints)) if hints else ""
    return f"yt-dlp failed: {message[:1200]}{suffix}"


def fetch_video_info(
    url: str,
    cookies_file: Path | None,
    ffmpeg_path: str,
) -> VideoInfo:
    import yt_dlp

    raw: Any = None
    last_error: Exception | None = None
    for player_clients in YOUTUBE_PLAYER_CLIENTS:
        options = _ytdlp_options(cookies_file, player_clients)
        options.update(
            {
                "skip_download": True,
                "extract_flat": False,
                "ffmpeg_location": str(Path(ffmpeg_path).parent),
            }
        )
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                raw = ydl.extract_info(url, download=False)
        except Exception as exc:  # noqa: BLE001 - try the next YouTube client.
            last_error = exc
            logger.warning(
                "YouTube metadata client %s failed: %s",
                ",".join(player_clients),
                str(exc)[:300],
            )
            continue
        if raw and isinstance(raw, dict):
            logger.info(
                "YouTube metadata resolved with client %s.",
                ",".join(player_clients),
            )
            break
        last_error = EngineError("yt-dlp did not return video metadata.")

    if not raw or not isinstance(raw, dict):
        if isinstance(last_error, EngineError):
            raise last_error
        raise EngineError(
            _download_error_message(last_error or EngineError("unknown error"))
        ) from last_error
    if raw.get("_type") in {"playlist", "multi_video"}:
        entries = [entry for entry in raw.get("entries") or [] if entry]
        if not entries:
            raise EngineError("The URL is a playlist with no playable video.")
        raw = entries[0]

    live_status = raw.get("live_status")
    if raw.get("is_live") or live_status in {"is_live", "is_upcoming"}:
        raise EngineError("Live or upcoming streams are not supported.")

    video_id = str(raw.get("id") or "video")
    title = str(raw.get("title") or video_id)
    duration_raw = raw.get("duration")
    try:
        duration = float(duration_raw) if duration_raw is not None else None
    except (TypeError, ValueError):
        duration = None

    return VideoInfo(
        video_id=video_id,
        title=title,
        duration=duration,
        uploader=raw.get("uploader") or raw.get("channel"),
        webpage_url=raw.get("webpage_url") or url,
    )


def download_video(
    url: str,
    info: VideoInfo,
    work_dir: Path,
    tools: Tools,
    cookies_file: Path | None,
    *,
    progress_callback: ProgressCallback | None = None,
) -> Path:
    import yt_dlp

    work_dir.mkdir(parents=True, exist_ok=True)
    progress = _DownloadProgress(progress_callback)
    format_spec = (
        "bv*[height<=720][vcodec^=avc1]+ba[acodec^=mp4a]/"
        "bv*[height<=720][vcodec^=avc1]+ba/"
        "b[height<=720][ext=mp4]/"
        "bv*[height<=720]+ba/"
        "b[height<=720]"
    )
    result: Any = None
    last_error: Exception | None = None
    for player_clients in YOUTUBE_PLAYER_CLIENTS:
        for stale in work_dir.glob("source.*"):
            if stale.is_file():
                stale.unlink(missing_ok=True)
        options = _ytdlp_options(cookies_file, player_clients)
        options.update(
            {
                "format": format_spec,
                "outtmpl": str(work_dir / "source.%(ext)s"),
                "merge_output_format": "mp4",
                "overwrites": True,
                "continuedl": True,
                "retries": 5,
                "fragment_retries": 5,
                "concurrent_fragment_downloads": 4,
                "progress_hooks": [progress.hook],
                "ffmpeg_location": str(Path(tools.ffmpeg).parent),
            }
        )

        logger.info(
            "Downloading at up to 720p with client %s: %s",
            ",".join(player_clients),
            info.title,
        )
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                result = ydl.extract_info(url, download=True)
        except Exception as exc:  # noqa: BLE001 - try the next client.
            last_error = exc
            logger.warning(
                "Download client %s failed: %s",
                ",".join(player_clients),
                str(exc)[:300],
            )
            continue
        if result:
            logger.info("Download completed with client %s.", ",".join(player_clients))
            break
        last_error = EngineError("yt-dlp did not return a download result.")

    if result is None:
        if isinstance(last_error, EngineError):
            raise last_error
        raise EngineError(
            _download_error_message(last_error or EngineError("unknown error"))
        ) from last_error

    candidates: list[Path] = []
    if isinstance(result, dict):
        for download in result.get("requested_downloads") or []:
            filepath = download.get("filepath")
            if filepath:
                candidates.append(Path(filepath))
    candidates.extend(work_dir.glob("source.*"))

    for path in candidates:
        if (
            path.is_file()
            and path.suffix.lower() not in {".part", ".ytdl"}
            and path.stat().st_size > 0
        ):
            logger.info("Downloaded: %s (%s)", path.name, _format_bytes(path.stat().st_size))
            return path

    raise EngineError("Download completed, but the source video file could not be found.")


# ---------------------------------------------------------------------------
# Audio + transcription
# ---------------------------------------------------------------------------


def extract_audio(
    source: Path,
    work_dir: Path,
    tools: Tools,
) -> tuple[Path, dict[str, Any]]:
    metadata = probe_media(source, tools)
    if not _has_stream(metadata, "audio"):
        raise EngineError("The downloaded video has no audio track to transcribe.")
    if not _has_stream(metadata, "video"):
        raise EngineError("The downloaded file has no video track.")

    audio_path = work_dir / "audio.mp3"
    logger.info("Extracting mono speech audio...")
    run_command(
        [
            tools.ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-i",
            source,
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "48k",
            "-map_metadata",
            "-1",
            audio_path,
        ],
        timeout=600,
        description="FFmpeg audio extraction",
    )
    if not audio_path.exists() or audio_path.stat().st_size == 0:
        raise EngineError("Audio extraction produced an empty file.")
    logger.info("Audio ready: %s", _format_bytes(audio_path.stat().st_size))
    return audio_path, metadata


def prepare_audio_chunks(
    audio_path: Path,
    work_dir: Path,
    tools: Tools,
) -> list[AudioChunk]:
    size = audio_path.stat().st_size
    if size <= MAX_GROQ_UPLOAD_BYTES:
        return [AudioChunk(path=audio_path, offset=0.0, index=0)]

    duration = media_duration(probe_media(audio_path, tools))
    if duration <= 0:
        raise EngineError("Could not determine audio duration for chunking.")

    chunks: list[AudioChunk] = []
    count = math.ceil(duration / AUDIO_CHUNK_SECONDS)
    logger.info(
        "Audio is %s (over the safe Groq upload size); splitting into %d chunks.",
        _format_bytes(size),
        count,
    )
    for index in range(count):
        start = index * AUDIO_CHUNK_SECONDS
        length = min(AUDIO_CHUNK_SECONDS, max(0.1, duration - start))
        chunk_path = work_dir / f"audio_part_{index + 1:03d}.mp3"
        run_command(
            [
                tools.ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostdin",
                "-ss",
                f"{start:.3f}",
                "-i",
                audio_path,
                "-t",
                f"{length:.3f}",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "48k",
                "-map_metadata",
                "-1",
                chunk_path,
            ],
            timeout=900,
            description=f"FFmpeg audio chunk {index + 1}",
        )
        chunk_size = chunk_path.stat().st_size
        if chunk_size > 25 * 1024 * 1024:
            raise EngineError(
                f"Audio chunk {index + 1} is still larger than Groq's 25 MB limit."
            )
        chunks.append(AudioChunk(path=chunk_path, offset=start, index=index))
        logger.info(
            "Prepared audio chunk %d/%d (%s at offset %s).",
            index + 1,
            count,
            _format_bytes(chunk_size),
            _format_clock(start),
        )
    return chunks


def groq_transcribe_file(
    audio_path: Path,
    *,
    api_key: str,
    base_url: str,
    model: str,
    language: str | None,
    max_attempts: int = 5,
) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/audio/transcriptions"
    last_error = "unknown error"

    for attempt in range(1, max_attempts + 1):
        try:
            with audio_path.open("rb") as handle:
                files = {
                    "file": (
                        audio_path.name,
                        handle,
                        "audio/mpeg",
                    )
                }
                data = {
                    "model": model,
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "word",
                    "temperature": "0",
                }
                if language:
                    data["language"] = language

                response = requests.post(
                    url,
                    headers={"Authorization": f"Bearer {api_key}"},
                    files=files,
                    data=data,
                    timeout=(30, 900),
                )
        except requests.RequestException as exc:
            last_error = f"network error: {exc}"
            if attempt >= max_attempts:
                break
            delay = _retry_delay(attempt)
            logger.warning(
                "Groq request failed (%s). Retrying in %.1fs (attempt %d/%d).",
                last_error,
                delay,
                attempt + 1,
                max_attempts,
            )
            time.sleep(delay)
            continue

        if response.status_code == 200:
            try:
                payload = response.json()
            except ValueError as exc:
                raise EngineError("Groq returned a non-JSON transcription response.") from exc
            if not isinstance(payload, dict):
                raise EngineError("Groq returned an unexpected transcription response.")
            return payload

        last_error = _clean_api_error(response)
        retryable = response.status_code == 429 or response.status_code >= 500
        if response.status_code == 413:
            raise EngineError(
                f"Groq rejected the audio file as too large: {last_error}"
            )
        if response.status_code in {401, 403}:
            raise EngineError(
                f"Groq authentication failed ({response.status_code}): {last_error}"
            )
        if not retryable or attempt >= max_attempts:
            break

        delay = _retry_delay(attempt, response)
        logger.warning(
            "Groq %s: %s. Retrying in %.1fs (attempt %d/%d).",
            response.status_code,
            last_error,
            delay,
            attempt + 1,
            max_attempts,
        )
        time.sleep(delay)

    raise EngineError(f"Groq transcription failed: {last_error}")


def _fallback_words_from_segments(
    segments: Iterable[dict[str, Any]],
    offset: float,
) -> list[Word]:
    """Best-effort timing if Groq omits the word-level array."""
    words: list[Word] = []
    for segment in segments:
        text = str(segment.get("text") or "").strip()
        tokens = text.split()
        if not tokens:
            continue
        try:
            seg_start = float(segment.get("start", 0.0)) + offset
            seg_end = float(segment.get("end", seg_start + 0.1)) + offset
        except (TypeError, ValueError):
            continue
        if seg_end <= seg_start:
            seg_end = seg_start + 0.1
        weights = [max(1, len(re.sub(r"\W", "", token))) + 1 for token in tokens]
        total_weight = sum(weights)
        cursor = seg_start
        for index, (token, weight) in enumerate(zip(tokens, weights)):
            end = seg_end if index == len(tokens) - 1 else cursor + (
                (seg_end - seg_start) * weight / total_weight
            )
            if end <= cursor:
                end = cursor + 0.04
            words.append(Word(text=token, start=cursor, end=end))
            cursor = end
    return words


def transcribe_audio(
    audio_path: Path,
    *,
    work_dir: Path,
    transcript_path: Path,
    tools: Tools,
    api_key: str,
    base_url: str,
    model: str,
    language: str | None,
    source_duration: float,
    progress_callback: ProgressCallback | None = None,
) -> Transcript:
    chunks = prepare_audio_chunks(audio_path, work_dir, tools)
    all_words: list[Word] = []
    all_segments: list[dict[str, Any]] = []
    text_parts: list[str] = []
    detected_language: str | None = None
    fallback_used = False

    for chunk in chunks:
        chunk_label = (
            f" chunk {chunk.index + 1}/{len(chunks)}" if len(chunks) > 1 else ""
        )
        logger.info("Transcribing%s with Groq %s...", chunk_label, model)
        _report_progress(
            progress_callback,
            50 + (chunk.index / len(chunks)) * 14,
            "transcribing",
            f"Transcribing speech with Groq{chunk_label}...",
        )
        payload = groq_transcribe_file(
            chunk.path,
            api_key=api_key,
            base_url=base_url,
            model=model,
            language=language,
        )

        if not detected_language and payload.get("language"):
            detected_language = str(payload["language"])

        raw_words = payload.get("words") or []
        chunk_words: list[Word] = []
        for item in raw_words:
            if not isinstance(item, dict):
                continue
            text = str(item.get("word") or item.get("text") or "").strip()
            if not text:
                continue
            try:
                start = float(item.get("start", 0.0)) + chunk.offset
                end = float(item.get("end", start)) + chunk.offset
            except (TypeError, ValueError):
                continue
            if not math.isfinite(start) or not math.isfinite(end):
                continue
            if end <= start:
                end = start + 0.06
            chunk_words.append(Word(text=text, start=max(0.0, start), end=max(0.0, end)))

        raw_segments = payload.get("segments") or []
        chunk_segments: list[dict[str, Any]] = []
        for segment in raw_segments:
            if not isinstance(segment, dict):
                continue
            try:
                start = float(segment.get("start", 0.0)) + chunk.offset
                end = float(segment.get("end", start)) + chunk.offset
            except (TypeError, ValueError):
                continue
            chunk_segments.append(
                {
                    "start": max(0.0, start),
                    "end": max(0.0, end),
                    "text": str(segment.get("text") or "").strip(),
                }
            )

        if not chunk_words:
            fallback_words = _fallback_words_from_segments(
                payload.get("segments") or [], chunk.offset
            )
            if not fallback_words:
                raise EngineError(
                    "Groq returned no word-level timestamps and no segment timestamps. "
                    "Check that the selected model supports verbose_json word timestamps."
                )
            chunk_words = fallback_words
            fallback_used = True
            logger.warning("Groq omitted word timestamps for this chunk; used estimated timing.")

        chunk_words.sort(key=lambda word: (word.start, word.end))
        all_words.extend(chunk_words)
        all_segments.extend(chunk_segments)
        text = str(payload.get("text") or "").strip()
        if text:
            text_parts.append(text)
        _report_progress(
            progress_callback,
            50 + ((chunk.index + 1) / len(chunks)) * 14,
            "transcribing",
            f"Transcribed chunk {chunk.index + 1}/{len(chunks)}.",
        )

    all_words.sort(key=lambda word: (word.start, word.end))
    if not all_words:
        raise EngineError("Transcription produced no words.")

    duration = source_duration or all_words[-1].end
    transcript = Transcript(
        text=" ".join(text_parts).strip(),
        language=detected_language,
        duration=duration,
        words=all_words,
        segments=all_segments,
        fallback_word_timestamps=fallback_used,
        chunk_count=len(chunks),
    )

    _write_json(
        transcript_path,
        {
            "language": transcript.language,
            "duration": round(transcript.duration, 3),
            "word_timestamps_fallback": transcript.fallback_word_timestamps,
            "chunk_count": transcript.chunk_count,
            "text": transcript.text,
            "words": [
                {
                    "text": word.text,
                    "start": round(word.start, 3),
                    "end": round(word.end, 3),
                }
                for word in transcript.words
            ],
            "segments": [
                {
                    "start": round(float(segment["start"]), 3),
                    "end": round(float(segment["end"]), 3),
                    "text": segment["text"],
                }
                for segment in transcript.segments
            ],
        },
    )
    logger.info(
        "Transcribed %d words in %s. Language: %s.",
        len(transcript.words),
        _format_clock(duration),
        transcript.language or "unknown",
    )
    return transcript


# ---------------------------------------------------------------------------
# Clip selection with DeepSeek
# ---------------------------------------------------------------------------


def _sentence_ends(text: str) -> bool:
    return bool(re.search(r"[.!?…。！？][\"')\]]?$", text.strip()))


def build_llm_cues(words: Sequence[Word]) -> list[dict[str, Any]]:
    cues: list[dict[str, Any]] = []
    current: list[Word] = []
    current_chars = 0

    def flush() -> None:
        nonlocal current, current_chars
        if not current:
            return
        cues.append(
            {
                "start": current[0].start,
                "end": current[-1].end,
                "text": " ".join(word.text for word in current).strip(),
            }
        )
        current = []
        current_chars = 0

    for word in words:
        if not word.text.strip():
            continue
        prospective_chars = current_chars + len(word.text) + (1 if current else 0)
        gap = word.start - current[-1].end if current else 0.0
        prospective_duration = word.end - current[0].start if current else 0.0

        should_break = bool(current) and (
            len(current) >= 12
            or prospective_chars > 100
            or gap > 0.8
            or prospective_duration > 7.5
            or _sentence_ends(current[-1].text)
        )
        if should_break:
            flush()

        current.append(word)
        current_chars += len(word.text) + (1 if len(current) > 1 else 0)

    flush()
    return cues


def _cue_lines(cues: Sequence[dict[str, Any]]) -> list[str]:
    lines = []
    for cue in cues:
        lines.append(
            f"[{_format_clock(float(cue['start']))} - "
            f"{_format_clock(float(cue['end']))}] {cue['text']}"
        )
    return lines


def _pack_cue_blocks(lines: Sequence[str], max_chars: int) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []
    current_chars = 0

    for line in lines:
        additional = len(line) + (1 if current else 0)
        if current and current_chars + additional > max_chars:
            blocks.append("\n".join(current))
            current = []
            current_chars = 0
        current.append(line)
        current_chars += len(line) + (1 if len(current) > 1 else 0)

    if current:
        blocks.append("\n".join(current))
    return blocks


def _parse_time(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        result = float(value)
        return result if math.isfinite(result) else None
    if isinstance(value, str):
        cleaned = value.strip().lower()
        cleaned = re.sub(r"\s*(?:seconds?|secs?|s)$", "", cleaned).strip()
        if not cleaned:
            return None
        try:
            if ":" in cleaned:
                parts = [float(part) for part in cleaned.split(":")]
                if len(parts) == 2:
                    return parts[0] * 60 + parts[1]
                if len(parts) == 3:
                    return parts[0] * 3600 + parts[1] * 60 + parts[2]
                return None
            return float(cleaned)
        except ValueError:
            return None
    return None


def _parse_score(value: Any) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        score = float(value)
    elif isinstance(value, str):
        match = re.search(r"\d+(?:\.\d+)?", value)
        score = float(match.group(0)) if match else 50.0
    else:
        score = 50.0
    if not math.isfinite(score):
        score = 50.0
    if score <= 1.0:
        score *= 100
    return max(0.0, min(100.0, score))


def _normalize_hook_headline(value: Any, fallback_title: str) -> str:
    def clean_text(text: Any) -> str:
        cleaned = str(text or "").strip()
        cleaned = re.sub(r"^[\"'“”‘’]+|[\"'“”‘’]+$", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" .:-")
        return cleaned

    for candidate in (value, fallback_title):
        words = clean_text(candidate).split()
        if len(words) >= 4:
            return " ".join(words[:5])
    return FALLBACK_HOOK_HEADLINE


def parse_deepseek_clips(content: str) -> list[dict[str, Any]]:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise EngineError("DeepSeek did not return parsable JSON.")
        try:
            payload = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise EngineError("DeepSeek returned malformed JSON.") from exc

    if isinstance(payload, list):
        clips = payload
    elif isinstance(payload, dict):
        clips = payload.get("clips")
    else:
        clips = None
    if not isinstance(clips, list) or not clips:
        raise EngineError("DeepSeek response did not include a non-empty `clips` list.")

    valid: list[dict[str, Any]] = []
    for item in clips:
        if not isinstance(item, dict):
            continue
        start = _parse_time(item.get("start"))
        end = _parse_time(item.get("end"))
        if start is None or end is None or end <= start:
            continue
        title = str(item.get("title") or "Viral clip").strip()
        valid.append(
            {
                "title": title,
                "start": start,
                "end": end,
                "hook": str(item.get("hook") or "").strip(),
                "hook_headline": _normalize_hook_headline(
                    item.get("hook_headline")
                    or item.get("headline")
                    or item.get("hook_title"),
                    title,
                ),
                "reason": str(item.get("reason") or "").strip(),
                "virality_score": _parse_score(item.get("virality_score", item.get("score"))),
            }
        )
    if not valid:
        raise EngineError("DeepSeek returned clips without valid start/end timestamps.")
    return valid


def call_deepseek_selection(
    *,
    transcript_text: str,
    video_title: str,
    video_duration: float,
    count: int,
    min_seconds: float,
    max_seconds: float,
    api_key: str,
    base_url: str,
    model: str,
    section_index: int = 1,
    section_count: int = 1,
    max_attempts: int = 4,
) -> list[dict[str, Any]]:
    section_note = (
        ""
        if section_count == 1
        else (
            f"\nThis transcript is section {section_index} of {section_count} of a longer "
            "video. Choose the best clips from this provided section only. Timestamps are "
            "global video timestamps."
        )
    )
    system_prompt = (
        "You are a world-class Indian short-form retention editor and viral storyteller, "
        "fluent in Telugu, Hindi, English, and natural Telugu-English code-switching. You "
        "edit podcasts and personal stories for Reels, Shorts, and TikTok. You think like "
        "a human editor: you find the story the audience will feel, not a transcript "
        "summary. You understand imperfect ASR, Indian cultural context, family, money, "
        "relationships, career, humour, status, identity, emotions, and life lessons. You "
        "never invent claims or timestamps. Return valid JSON only."
    )
    user_prompt = f"""Video title: {video_title}
Video duration: {_format_clock(video_duration)}
Choose exactly {count} standalone clips for vertical Shorts/Reels.
Flexible clip length: {min_seconds:.0f}–{max_seconds:.0f} seconds. Use the length each
story actually needs; do not force every clip to be the same length.{section_note}

STEP 1 — RECONSTRUCT THE SPEECH BEFORE YOU JUDGE IT
The transcript may contain broken Telugu, Hindi, or Indian-English ASR, missing words,
wrong word boundaries, transliteration, or code-switching. Reconstruct the intended
meaning from surrounding context first. Do not quote obvious ASR errors in the title,
hook headline, or reason. Preserve the speaker's language and voice; do not translate
the story into a different language.

STEP 2 — EDIT LIKE AN INDIAN PODCAST / STORYTELLING EDITOR
1) TRUE HOOK IN THE FIRST 3 SECONDS
   Start on the first spoken word of a story that creates instant curiosity, laughter,
   tension, surprise, or emotional recognition. No greetings, no introductions, no
   throat-clearing, no context before the hook.
2) COMPLETE ARC, NOT A DURATION TARGET
   HOOK -> TENSION / TURN / PROOF -> PAYOFF. Start on a natural breath or the hook
   sentence. End only after the complete punchline, reveal, answer, lesson, or emotional
   payoff. Never cut mid-thought, mid-example, mid-sentence, or before the resolution.
3) FLEXIBLE 30–90 SECONDS
   Choose the natural length of the story. An 84-second story that fully lands is better
   than a chopped 60-second story. If the complete story needs 76 seconds, keep 76. If it
   naturally lands at 38, keep 38. Never pad with filler and never force a uniform length.
   If a story would run past {max_seconds:.0f} seconds, trim the setup, not the payoff; if
   it is shorter than {min_seconds:.0f}, choose a stronger story instead of padding it.
4) FINAL PAYOFF
   The last spoken line must land a conclusion, punchline, emotional release, reversal,
   or actionable insight. Do not end on filler, a tangent, a new question, or a sentence
   that merely stops.
5) STORY QUALITY
   Prioritise emotionally gripping, funny, surprising, insightful, or deeply relatable
   standalone stories. Prefer specificity, stakes, conflict, family/career/relationship
   truths, money lessons, sharp opinions, laughter, and earned emotion.
   Avoid sponsor reads, housekeeping, rambling, intro chatter, repeated points, vague
   motivation, clips needing previous context, and clips that are merely informative.
6) ONE IDEA PER CLIP
   Each clip must be understandable with no outside context and must not overlap another
   selected clip. Stay inside 0:00 to {_format_clock(video_duration)}. Use only words
   supported by the transcript.

HOOK HEADLINE:
- Write a punchy on-screen headline of EXACTLY 4-5 words.
- Use clean Telugu, clean English, or natural Telugu-English code-mix, matching the clip.
- Fix ASR spelling and transliteration in the headline.
- It must tease the payoff without spoiling it.
- No hashtags, emoji, quotation marks, or vague phrases like "This Is Crazy."
- Examples: "Most People Quit Too Early", "The 80 Percent Trap", "Illu Kavali Job Kavali",
  "Stop Chasing Motivation Traps".

TRANSCRIPT WITH TIMESTAMPS
{transcript_text}

Return exactly {count} clips in this JSON shape (timestamps in seconds, numbers not strings):
{{
  "clips": [
    {{
      "rank": 1,
      "title": "Short, clickable title",
      "hook_headline": "Most People Quit Too Early",
      "start": 12.3,
      "end": 84.6,
      "hook": "The first spoken line that stops the scroll",
      "reason": "Why this complete story arc, hook, and payoff retain viewers",
      "virality_score": 92
    }}
  ]
}}"""

    url = f"{base_url.rstrip('/')}/chat/completions"
    request_payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.6,
        "max_tokens": 3000,
        "response_format": {"type": "json_object"},
        "stream": False,
    }

    last_error = "unknown error"
    for attempt in range(1, max_attempts + 1):
        try:
            response = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=request_payload,
                timeout=(30, 300),
            )
        except requests.RequestException as exc:
            last_error = f"network error: {exc}"
            if attempt >= max_attempts:
                break
            delay = _retry_delay(attempt)
            logger.warning(
                "DeepSeek request failed (%s). Retrying in %.1fs (attempt %d/%d).",
                last_error,
                delay,
                attempt + 1,
                max_attempts,
            )
            time.sleep(delay)
            continue

        if response.status_code == 200:
            try:
                body = response.json()
                content = body["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise EngineError("DeepSeek returned an unexpected response shape.") from exc
            usage = body.get("usage") or {}
            if usage:
                logger.info(
                    "DeepSeek tokens: %s prompt + %s completion.",
                    usage.get("prompt_tokens", "?"),
                    usage.get("completion_tokens", "?"),
                )
            return parse_deepseek_clips(str(content))

        last_error = _clean_api_error(response)
        retryable = response.status_code == 429 or response.status_code >= 500
        if response.status_code in {401, 403}:
            raise EngineError(
                f"DeepSeek authentication failed ({response.status_code}): {last_error}"
            )
        if response.status_code == 402:
            raise EngineError(f"DeepSeek account has insufficient balance: {last_error}")
        if not retryable or attempt >= max_attempts:
            break

        delay = _retry_delay(attempt, response)
        logger.warning(
            "DeepSeek %s: %s. Retrying in %.1fs (attempt %d/%d).",
            response.status_code,
            last_error,
            delay,
            attempt + 1,
            max_attempts,
        )
        time.sleep(delay)

    raise EngineError(f"DeepSeek clip selection failed: {last_error}")


def _normalize_clip(
    raw: dict[str, Any],
    words: Sequence[Word],
    duration: float,
    min_seconds: float,
    max_seconds: float,
) -> ClipCandidate | None:
    if not words or duration <= 0:
        return None

    target_start = max(0.0, min(duration, float(raw["start"])))
    target_end = max(0.0, min(duration, float(raw["end"])))
    if target_end - target_start < 2.0:
        return None

    start_index = min(
        range(len(words)),
        key=lambda index: abs(words[index].start - target_start),
    )
    end_candidates = range(start_index, len(words))
    end_index = min(
        end_candidates,
        key=lambda index: abs(words[index].end - target_end),
    )
    end_index = max(end_index, start_index)

    # If the model overruns, trim setup time from the front and preserve the
    # selected payoff at the end. Never force-fixed clip durations.
    while (
        start_index < end_index
        and words[end_index].end - words[start_index].start > max_seconds
    ):
        if start_index + 1 < end_index:
            start_index += 1
        else:
            end_index -= 1

    # Reach the requested minimum by reclaiming setup if possible, not by
    # tacking filler onto the payoff.
    while (
        start_index > 0
        and words[end_index].end - words[start_index].start < min_seconds
        and words[end_index].end - words[start_index - 1].start <= max_seconds
    ):
        start_index -= 1
    while (
        end_index + 1 < len(words)
        and words[end_index].end - words[start_index].start < min_seconds
        and words[end_index + 1].end - words[start_index].start <= max_seconds
    ):
        end_index += 1

    word_start = words[start_index].start
    word_end = words[end_index].end
    if word_end <= word_start:
        return None

    # Add tiny breathing room only when it fits inside the duration cap.
    budget = max_seconds - (word_end - word_start)
    lead = min(0.08, max(0.0, budget / 2))
    tail = min(0.16, max(0.0, budget - lead))
    clip_start = max(0.0, word_start - lead)
    clip_end = min(duration, word_end + tail)
    if clip_end - clip_start < 5.0:
        return None

    title = str(raw.get("title") or "Viral clip").strip()
    return ClipCandidate(
        title=title,
        start=clip_start,
        end=clip_end,
        hook=str(raw.get("hook") or "").strip(),
        reason=str(raw.get("reason") or "").strip(),
        virality_score=float(raw.get("virality_score") or 50.0),
        hook_headline=_normalize_hook_headline(
            raw.get("hook_headline"),
            title,
        ),
    )


def _overlap_seconds(first: ClipCandidate, second: ClipCandidate) -> float:
    return max(0.0, min(first.end, second.end) - max(first.start, second.start))


def select_clips(
    transcript: Transcript,
    *,
    video_title: str,
    num_clips: int,
    min_seconds: float,
    max_seconds: float,
    api_key: str,
    base_url: str,
    model: str,
) -> list[ClipCandidate]:
    cues = build_llm_cues(transcript.words)
    if not cues:
        raise EngineError("No transcript cues were available for clip selection.")
    lines = _cue_lines(cues)
    blocks = _pack_cue_blocks(lines, MAX_TRANSCRIPT_CHARS_PER_REQUEST)

    raw_candidates: list[dict[str, Any]] = []
    for index, block in enumerate(blocks, start=1):
        logger.info(
            "Asking DeepSeek to pick clips%s...",
            f" from transcript section {index}/{len(blocks)}" if len(blocks) > 1 else "",
        )
        block_candidates = call_deepseek_selection(
            transcript_text=block,
            video_title=video_title,
            video_duration=transcript.duration,
            count=num_clips,
            min_seconds=min_seconds,
            max_seconds=max_seconds,
            api_key=api_key,
            base_url=base_url,
            model=model,
            section_index=index,
            section_count=len(blocks),
        )
        raw_candidates.extend(block_candidates)

    normalized: list[ClipCandidate] = []
    for raw in raw_candidates:
        clip = _normalize_clip(
            raw,
            transcript.words,
            transcript.duration,
            min_seconds,
            max_seconds,
        )
        if clip is not None:
            normalized.append(clip)

    if not normalized:
        raise EngineError("DeepSeek's clip timestamps did not align to any transcript words.")

    # Remove near-duplicate moments, keeping the higher-scored candidate.
    normalized.sort(key=lambda clip: clip.virality_score, reverse=True)
    deduped: list[ClipCandidate] = []
    for clip in normalized:
        duplicate = False
        for kept in deduped:
            overlap = _overlap_seconds(clip, kept)
            shorter = max(0.001, min(clip.duration, kept.duration))
            if overlap / shorter > 0.75:
                duplicate = True
                break
        if not duplicate:
            deduped.append(clip)

    chosen: list[ClipCandidate] = []
    for clip in deduped:
        if all(_overlap_seconds(clip, kept) <= 0.05 for kept in chosen):
            chosen.append(clip)
        if len(chosen) == num_clips:
            break

    if len(chosen) < num_clips:
        for clip in deduped:
            if clip in chosen:
                continue
            chosen.append(clip)
            logger.warning("Not enough non-overlapping candidates; allowing a small overlap.")
            if len(chosen) == num_clips:
                break

    if len(chosen) < num_clips:
        raise EngineError(
            f"DeepSeek produced only {len(chosen)} usable clip(s); {num_clips} were requested. "
            "Try again or use a longer source video."
        )

    chosen = chosen[:num_clips]
    for rank, clip in enumerate(
        sorted(chosen, key=lambda item: item.virality_score, reverse=True),
        start=1,
    ):
        clip.rank = rank
    chosen.sort(key=lambda clip: clip.rank)
    return chosen


# ---------------------------------------------------------------------------
# Captions + rendering
# ---------------------------------------------------------------------------


def _ass_escape(text: str) -> str:
    return (
        text.replace("\\", r"\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
        .replace("\r", " ")
        .replace("\n", " ")
        .strip()
    )


def _ass_timestamp(seconds: float) -> str:
    total_cs = max(0, round(seconds * 100))
    hours, remainder = divmod(total_cs, 360_000)
    minutes, remainder = divmod(remainder, 6_000)
    secs, centis = divmod(remainder, 100)
    return f"{hours:d}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _split_subtitle_lines(word_texts: Sequence[str], max_line_chars: int = 15) -> int:
    """Return the number of words on the first line."""
    total = sum(len(text) for text in word_texts) + max(0, len(word_texts) - 1)
    if total <= max_line_chars or len(word_texts) <= 1:
        return len(word_texts)
    best_index = 1
    best_delta = 999
    for index in range(1, len(word_texts)):
        first = sum(len(text) for text in word_texts[:index]) + index - 1
        second = sum(len(text) for text in word_texts[index:]) + (
            len(word_texts) - index - 1
        )
        delta = abs(first - second)
        if delta < best_delta:
            best_delta = delta
            best_index = index
    return best_index


def _render_phrase_text(words: Sequence[Word]) -> str:
    """Render one stable 3-4 word phrase without per-word event flicker."""
    escaped = [_ass_escape(word.text) for word in words]
    split_at = _split_subtitle_lines(escaped)
    first_line = " ".join(escaped[:split_at])
    second_line = " ".join(escaped[split_at:])
    return first_line + (r"\N" + second_line if second_line else "")


def _group_words(words: Sequence[Word], style: SubtitleStyle) -> list[list[Word]]:
    """Build mostly 3-4 word caption phrases instead of one event per word."""
    groups: list[list[Word]] = []
    current: list[Word] = []
    current_chars = 0
    max_words = min(4, max(3, style.max_words))

    def flush() -> None:
        nonlocal current, current_chars
        if current:
            groups.append(current)
        current = []
        current_chars = 0

    for word in words:
        if not word.text.strip():
            continue
        prospective_chars = current_chars + len(word.text) + (1 if current else 0)
        gap = word.start - current[-1].end if current else 0.0
        duration = word.end - current[0].start if current else 0.0

        if current and len(current) >= max_words:
            flush()
        elif current and len(current) >= 3:
            if (
                _sentence_ends(current[-1].text)
                or gap > 0.9
                or prospective_chars > style.max_chars
                or duration > style.max_seconds
            ):
                flush()
        elif current and gap > 2.2:
            flush()

        current.append(word)
        current_chars += len(word.text) + (1 if len(current) > 1 else 0)

    flush()
    if len(groups) >= 2 and len(groups[-1]) < 3:
        merged = groups[-2] + groups[-1]
        if len(merged) <= 4:
            groups[-2] = merged
            groups.pop()
        elif len(merged) in {6, 7}:
            split_at = 3 if len(merged) == 6 else 4
            groups[-2] = merged[:split_at]
            groups[-1] = merged[split_at:]
    return groups


def generate_ass(
    clip: ClipCandidate,
    words: Sequence[Word],
    style: SubtitleStyle,
) -> str:
    clip_duration = clip.duration
    local_words: list[Word] = []
    for word in words:
        if word.end <= clip.start + 0.01 or word.start >= clip.end - 0.01:
            continue
        start = max(0.0, word.start - clip.start)
        end = min(clip_duration, word.end - clip.start)
        if end <= start:
            continue
        text = word.text.strip()
        if not text:
            continue
        local_words.append(Word(text=text, start=start, end=end))
    local_words.sort(key=lambda word: (word.start, word.end))

    groups = _group_words(local_words, style)
    headline_text = (clip.hook_headline or clip.title or FALLBACK_HOOK_HEADLINE).upper()
    banner_text = _ass_escape(headline_text)
    is_telugu = bool(TELUGU_SCRIPT_RE.search(headline_text)) or any(
        TELUGU_SCRIPT_RE.search(word.text) for word in local_words
    )
    font_name = style.telugu_font if is_telugu else style.font
    caption_size = (
        max(52, round(style.font_size * 0.84))
        if is_telugu
        else style.font_size
    )
    base_hook_size = max(38, min(72, round(caption_size * 0.64)))
    hook_size = (
        max(32, round(base_hook_size * 24 / len(headline_text)))
        if len(headline_text) > 24
        else base_hook_size
    )
    header = f"""[Script Info]
Title: ClipForge AI
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ClipForge,{font_name},{caption_size},&H00FFFFFF,&H00{style.active_color},&H7A000000,&H7A000000,-1,0,0,0,100,100,0,0,3,12,0,2,60,60,380,1
Style: HookBg,{font_name},20,&H6E000000,&H6E000000,&H6E000000,&H6E000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: HookAccent,{font_name},20,&H00{style.active_color},&H00{style.active_color},&H00{style.active_color},&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Hook,{font_name},{hook_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,2,5,50,50,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []

    banner_end = _ass_timestamp(clip_duration)
    events.append(
        "Dialogue: 0,0:00:00.00,"
        f"{banner_end},HookBg,,0,0,0,,"
        r"{\an7\pos(90,108)\fad(180,300)\p1}"
        "m 0 0 l 900 0 900 92 0 92"
        r"{\p0}"
    )
    events.append(
        "Dialogue: 1,0:00:00.00,"
        f"{banner_end},HookAccent,,0,0,0,,"
        r"{\an7\pos(90,200)\fad(180,300)\p1}"
        "m 0 0 l 900 0 900 4 0 4"
        r"{\p0}"
    )
    events.append(
        "Dialogue: 2,0:00:00.00,"
        f"{banner_end},Hook,,0,0,0,,"
        r"{\an5\pos(540,154)\fad(180,300)}"
        f"{banner_text}"
    )

    for group_index, group in enumerate(groups):
        next_group_start = (
            groups[group_index + 1][0].start if group_index + 1 < len(groups) else None
        )
        event_start = max(0.0, min(clip_duration, group[0].start))
        event_end = min(clip_duration, group[-1].end + 0.35)
        if next_group_start is not None:
            event_end = min(event_end, next_group_start)
        if event_end <= event_start:
            continue

        text = _render_phrase_text(group)
        events.append(
            f"Dialogue: 3,{_ass_timestamp(event_start)},"
            f"{_ass_timestamp(event_end)},ClipForge,,0,0,0,,{text}"
        )

    return header + "\n".join(events) + "\n"


def _prepare_render_fonts(run_dir: Path) -> str | None:
    if not FONT_ASSETS_DIR.is_dir():
        return None
    font_files = [
        path
        for path in FONT_ASSETS_DIR.iterdir()
        if path.suffix.lower() in {".ttf", ".otf"}
    ]
    if not font_files:
        return None
    fonts_dir = run_dir / "fonts"
    fonts_dir.mkdir(parents=True, exist_ok=True)
    for font_file in font_files:
        destination = fonts_dir / font_file.name
        if (
            not destination.exists()
            or destination.stat().st_size != font_file.stat().st_size
        ):
            shutil.copy2(font_file, destination)
    return fonts_dir.name


def render_clip(
    *,
    source: Path,
    clip: ClipCandidate,
    ass_path: Path,
    output_path: Path,
    run_dir: Path,
    tools: Tools,
    fps: int,
    crop_plan: CropPlan | None = None,
    source_width: int | None = None,
    source_height: int | None = None,
) -> Path:
    partial_path = output_path.with_name(output_path.stem + "_partial.mp4")
    if partial_path.exists():
        partial_path.unlink()

    if crop_plan is None:
        if not source_width or not source_height:
            metadata = probe_media(source, tools)
            dimensions = video_dimensions(metadata)
            if dimensions is None:
                raise EngineError("Could not determine source dimensions for rendering.")
            source_width, source_height = dimensions
        crop_plan = _centered_crop_plan(source_width, source_height)

    fonts_dir = _prepare_render_fonts(run_dir)
    subtitles_filter = f"subtitles={ass_path.name}"
    if fonts_dir:
        subtitles_filter += f":fontsdir={fonts_dir}"
    use_vignette = VIGNETTE_PATH.is_file()
    base_chain = (
        "[0:v]setpts=PTS-STARTPTS,"
        f"crop=w={crop_plan.crop_width}:h={crop_plan.crop_height}:"
        f"x={crop_plan.x}:y={crop_plan.y},"
        "scale=1080:1920:flags=lanczos,setsar=1"
    )
    if use_vignette:
        filter_complex = (
            f"{base_chain}[base];"
            f"[base][1:v]overlay=0:0:format=auto,{subtitles_filter}[vout];"
            "[0:a]asetpts=PTS-STARTPTS[aout]"
        )
    else:
        filter_complex = (
            f"{base_chain},{subtitles_filter}[vout];"
            "[0:a]asetpts=PTS-STARTPTS[aout]"
        )

    logger.info(
        "Rendering clip %d (%s - %s) with stable %s crop...",
        clip.rank,
        _format_clock(clip.start),
        _format_clock(clip.end),
        crop_plan.method,
    )
    command: list[str | Path] = [
        tools.ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-ss",
        f"{clip.start:.3f}",
        "-accurate_seek",
        "-i",
        source,
    ]
    if use_vignette:
        command.extend(
            [
                "-loop",
                "1",
                "-framerate",
                str(fps),
                "-i",
                VIGNETTE_PATH,
            ]
        )
    command.extend(
        [
            "-t",
            f"{clip.duration:.3f}",
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-profile:v",
            "high",
            "-level",
            "4.2",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-fps_mode",
            "cfr",
            "-c:a",
            "aac",
            "-aac_coder",
            "fast",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-async",
            "1",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            partial_path.name,
        ]
    )
    try:
        run_command(
            command,
            cwd=run_dir,
            timeout=1800,
            description=f"FFmpeg render for clip {clip.rank}",
        )
    except Exception:
        if partial_path.exists():
            partial_path.unlink()
        raise

    partial_path.replace(output_path)
    metadata = probe_media(output_path, tools)
    dimensions = video_dimensions(metadata)
    if dimensions != (1080, 1920):
        logger.warning(
            "Clip %d rendered at %sx%s instead of 1080x1920.",
            clip.rank,
            dimensions[0] if dimensions else "?",
            dimensions[1] if dimensions else "?",
        )
    logger.info(
        "Clip %d ready: %s (%s).",
        clip.rank,
        output_path.name,
        _format_bytes(output_path.stat().st_size),
    )
    return output_path


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


def _require_keys() -> tuple[str, str]:
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    deepseek_key = (os.getenv("DEEPSEEK_API_KEY") or "").strip()
    missing = []
    if not groq_key:
        missing.append("GROQ_API_KEY")
    if not deepseek_key:
        missing.append("DEEPSEEK_API_KEY")
    if missing:
        raise EngineError(
            "Missing API key(s): "
            + ", ".join(missing)
            + ". Add them to backend/.env (copy backend/.env.example if needed)."
        )
    return groq_key, deepseek_key


def _default_cookies_path() -> Path:
    """Prefer /tmp for containers, falling back to the OS temp directory."""
    try:
        DEFAULT_COOKIES_PATH.parent.mkdir(parents=True, exist_ok=True)
        return DEFAULT_COOKIES_PATH
    except OSError:
        return Path(tempfile.gettempdir()) / "yt_cookies.txt"


def prepare_cookies_from_env() -> Path | None:
    """Decode YTDLP_COOKIES_B64 into a private Netscape cookies file.

    Returns the cookies path when a decoded or configured file exists. Invalid
    base64 is logged and ignored so a bad secret does not take the API down.
    """
    encoded = (os.getenv("YTDLP_COOKIES_B64") or "").strip()
    configured = (os.getenv("YTDLP_COOKIES_FILE") or "").strip()
    path = Path(configured).expanduser() if configured else _default_cookies_path()

    if encoded:
        try:
            normalized = encoded.replace("-", "+").replace("_", "/")
            padding = "=" * (-len(normalized) % 4)
            decoded = base64.b64decode(normalized + padding, validate=False)
            if not decoded:
                raise ValueError("decoded cookies are empty")
            if len(decoded) > MAX_COOKIES_BYTES:
                raise ValueError("decoded cookies exceed 5 MB")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(decoded)
            try:
                path.chmod(0o600)
            except OSError:
                pass
            logger.info("Decoded YTDLP_COOKIES_B64 to %s.", path)
        except Exception as exc:  # noqa: BLE001 - never block startup on bad cookies.
            logger.warning("Could not decode YTDLP_COOKIES_B64: %s", exc)

    if path.is_file() and path.stat().st_size > 0:
        return path
    return None


def _cookies_path() -> Path | None:
    prepared = prepare_cookies_from_env()
    if prepared is not None:
        return prepared
    raw = (os.getenv("YTDLP_COOKIES_FILE") or "").strip()
    if not raw:
        return None
    raise EngineError(f"YTDLP_COOKIES_FILE does not exist: {Path(raw)}")


def _make_run_dir(output_dir: Path | None, info: VideoInfo) -> Path:
    if output_dir is not None:
        run_dir = output_dir.expanduser().resolve()
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    slug = _slugify(info.title, fallback=_slugify(info.video_id, fallback="video"))
    base = DEFAULT_OUTPUT_ROOT / f"{slug}_{_slugify(info.video_id, fallback='video')}"
    if base.exists() and any(base.iterdir()):
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = base.with_name(f"{base.name}_{timestamp}")
    base.mkdir(parents=True, exist_ok=True)
    return base


def _render_filename(clip: ClipCandidate) -> str:
    slug = _slugify(clip.title, max_length=40, fallback="clip")
    return f"clip_{clip.rank:02d}_{slug}.mp4"


def run_pipeline(
    args: argparse.Namespace,
    *,
    progress_callback: ProgressCallback | None = None,
    local_source: Path | None = None,
    local_title: str | None = None,
) -> Path:
    _report_progress(progress_callback, 1, "starting", "Preparing the engine...")
    groq_key, deepseek_key = _require_keys()
    tools = locate_tools()
    style = SubtitleStyle.from_env(args.font, args.font_size)

    groq_model = (os.getenv("GROQ_WHISPER_MODEL") or "whisper-large-v3").strip()
    groq_base_url = (
        os.getenv("GROQ_BASE_URL") or "https://api.groq.com/openai/v1"
    ).strip()
    deepseek_model = (os.getenv("DEEPSEEK_MODEL") or "deepseek-chat").strip()
    deepseek_base_url = (
        os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com"
    ).strip()

    if args.clip_seconds <= 5:
        raise EngineError("--clip-seconds must be greater than 5.")
    if not 1 <= args.num_clips <= 10:
        raise EngineError("--num-clips must be between 1 and 10.")
    if not 1 <= args.fps <= 120:
        raise EngineError("--fps must be between 1 and 120.")
    if args.min_clip_seconds <= 0:
        raise EngineError("--min-clip-seconds must be greater than 0.")
    min_seconds = min(args.min_clip_seconds, args.clip_seconds)
    if min_seconds >= args.clip_seconds:
        min_seconds = max(5.0, args.clip_seconds * 0.5)

    logger.info("ClipForge AI engine v%s", VERSION)
    if local_source is not None:
        source_path = local_source.expanduser().resolve()
        if not source_path.is_file():
            raise EngineError("The uploaded video file is missing.")
        title = (local_title or source_path.stem or "Uploaded video").strip()[:200]
        info = VideoInfo(
            video_id=_slugify(title, fallback="upload"),
            title=title,
            duration=None,
            uploader=None,
            webpage_url=f"upload://{_slugify(title, fallback='upload')}",
        )
        run_dir = _make_run_dir(args.output_dir, info)
        work_dir = run_dir / "_work"
        work_dir.mkdir(parents=True, exist_ok=True)
        source = source_path
        logger.info("Title: %s", info.title)
        logger.info("Output: %s", run_dir)
        _report_progress(
            progress_callback,
            10,
            "preparing_audio",
            f"Reading “{info.title}”...",
        )
    else:
        logger.info("Fetching video metadata...")
        _report_progress(
            progress_callback,
            3,
            "fetching_metadata",
            "Fetching video details from YouTube...",
        )
        cookies_file = _cookies_path()
        info = fetch_video_info(args.url, cookies_file, tools.ffmpeg)
        run_dir = _make_run_dir(args.output_dir, info)
        work_dir = run_dir / "_work"
        work_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Title: %s", info.title)
        if info.duration:
            logger.info("Duration: %s", _format_clock(info.duration))
        logger.info("Output: %s", run_dir)
        _report_progress(
            progress_callback,
            7,
            "fetching_metadata",
            f"Found “{info.title}”. Starting download...",
        )
        source = download_video(
            args.url,
            info,
            work_dir,
            tools,
            cookies_file,
            progress_callback=progress_callback,
        )

    _report_progress(
        progress_callback,
        37,
        "preparing_audio",
        "Preparing audio for transcription...",
    )
    source_metadata = probe_media(source, tools)
    source_duration = media_duration(source_metadata) or info.duration or 0.0
    if source_duration <= 0:
        raise EngineError("Could not determine the source video duration.")
    dimensions = video_dimensions(source_metadata)
    if dimensions:
        logger.info("Source resolution: %dx%d", dimensions[0], dimensions[1])

    _report_progress(
        progress_callback,
        40,
        "extracting_audio",
        "Extracting the speech track...",
    )
    audio_path, _ = extract_audio(source, work_dir, tools)
    _report_progress(
        progress_callback,
        46,
        "preparing_transcription",
        "Audio ready. Sending it to Groq Whisper...",
    )
    transcript_path = run_dir / "transcript.json"
    transcript = transcribe_audio(
        audio_path,
        work_dir=work_dir,
        transcript_path=transcript_path,
        tools=tools,
        api_key=groq_key,
        base_url=groq_base_url,
        model=groq_model,
        language=args.language,
        source_duration=source_duration,
        progress_callback=progress_callback,
    )

    _report_progress(
        progress_callback,
        67,
        "selecting_clips",
        "DeepSeek is finding the three strongest moments...",
    )
    clips = select_clips(
        transcript,
        video_title=info.title,
        num_clips=args.num_clips,
        min_seconds=min_seconds,
        max_seconds=args.clip_seconds,
        api_key=deepseek_key,
        base_url=deepseek_base_url,
        model=deepseek_model,
    )
    _report_progress(
        progress_callback,
        73,
        "rendering",
        f"Selected {len(clips)} clips. Rendering vertical video...",
    )
    selection_path = run_dir / "selection.json"
    _write_json(
        selection_path,
        {
            "model": deepseek_model,
            "video_title": info.title,
            "video_duration": round(source_duration, 3),
            "clips": [clip.to_dict() for clip in clips],
        },
    )
    for clip in clips:
        logger.info(
            "Selected #%d: %s [%s - %s] score %.1f - %s",
            clip.rank,
            clip.title,
            _format_clock(clip.start),
            _format_clock(clip.end),
            clip.virality_score,
            clip.hook or clip.reason or "no hook supplied",
        )

    face_tracking_enabled = bool(getattr(args, "face_tracking", True))
    face_backend = str(getattr(args, "face_detector", "auto") or "auto")
    face_sample_seconds = _env_float("FACE_SAMPLE_SECONDS", 0.4, 0.2, 2.0)
    face_window_seconds = _env_float("FACE_WINDOW_SECONDS", 2.0, 0.5, 6.0)
    detector: ActiveSpeakerDetector | None = None
    if face_tracking_enabled:
        _report_progress(
            progress_callback,
            74,
            "tracking_faces",
            "Initializing active-speaker tracking...",
        )
        try:
            detector = ActiveSpeakerDetector.create(face_backend)
        except Exception as exc:  # noqa: BLE001 - degrade to centered crops.
            logger.warning("Face tracking disabled: %s", exc)

    output_files: list[Path] = []
    crop_summaries: dict[int, dict[str, Any]] = {}
    try:
        for index, clip in enumerate(clips):
            _report_progress(
                progress_callback,
                74 + (index / len(clips)) * 2,
                "tracking_faces",
                f"Choosing a stable speaker crop for clip {index + 1} of {len(clips)}...",
            )
            crop_plan: CropPlan | None = None
            if detector is not None and dimensions is not None:
                try:
                    crop_plan = analyze_active_speaker(
                        source=source,
                        clip=clip,
                        source_width=dimensions[0],
                        source_height=dimensions[1],
                        detector=detector,
                        sample_seconds=face_sample_seconds,
                        window_seconds=face_window_seconds,
                    )
                    logger.info(
                        "Stable crop for clip %d: %s, %d/%d samples found a face.",
                        clip.rank,
                        crop_plan.method,
                        crop_plan.detected_frames,
                        crop_plan.sampled_frames,
                    )
                except Exception as exc:  # noqa: BLE001 - keep the render job alive.
                    logger.warning(
                        "Face tracking failed for clip %d; using center crop: %s",
                        clip.rank,
                        exc,
                    )
            if crop_plan is None and dimensions is not None:
                crop_plan = _centered_crop_plan(dimensions[0], dimensions[1])
            if crop_plan is not None:
                crop_summaries[clip.rank] = crop_plan.summary()

            _report_progress(
                progress_callback,
                76 + (index / len(clips)) * 18,
                "rendering",
                f"Rendering clip {index + 1} of {len(clips)}...",
            )
            ass_text = generate_ass(clip, transcript.words, style)
            ass_path = run_dir / f"clip_{clip.rank:02d}.ass"
            ass_path.write_text(ass_text, encoding="utf-8")

            output_path = run_dir / _render_filename(clip)
            render_clip(
                source=source,
                clip=clip,
                ass_path=ass_path,
                output_path=output_path,
                run_dir=run_dir,
                tools=tools,
                fps=args.fps,
                crop_plan=crop_plan,
                source_width=dimensions[0] if dimensions else None,
                source_height=dimensions[1] if dimensions else None,
            )
            output_files.append(output_path)
            _report_progress(
                progress_callback,
                76 + ((index + 1) / len(clips)) * 18,
                "rendering",
                f"Clip {index + 1} of {len(clips)} rendered.",
            )
    finally:
        if detector is not None:
            detector.close()

    _report_progress(
        progress_callback,
        96,
        "finalizing",
        "Writing the project manifest...",
    )
    manifest_path = run_dir / "manifest.json"
    _write_json(
        manifest_path,
        {
            "engine": "ClipForge AI",
            "engine_version": VERSION,
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source": {
                "url": info.webpage_url,
                "id": info.video_id,
                "title": info.title,
                "uploader": info.uploader,
                "duration": round(source_duration, 3),
                "file": source.name,
            },
            "models": {
                "transcription": groq_model,
                "clip_selection": deepseek_model,
            },
            "settings": {
                "num_clips": args.num_clips,
                "max_clip_seconds": args.clip_seconds,
                "min_clip_seconds": min_seconds,
                "crop": (
                    "stable active-speaker 9:16"
                    if any(
                        int(item.get("detected_frames") or 0) > 0
                        for item in crop_summaries.values()
                    )
                    else "stable center 9:16"
                ),
                "face_detector": detector.method if detector is not None else None,
                "vignette": VIGNETTE_PATH.is_file(),
                "captions": "clean 3-4 word phrase events, dark background, safe margin",
                "output_resolution": "1080x1920",
                "fps": args.fps,
            },
            "transcript": {
                "file": transcript_path.name,
                "language": transcript.language,
                "word_count": len(transcript.words),
                "word_timestamps_fallback": transcript.fallback_word_timestamps,
                "audio_chunks": transcript.chunk_count,
            },
            "clips": [
                {
                    **clip.to_dict(),
                    "file": output_path.name,
                    "subtitles": f"clip_{clip.rank:02d}.ass",
                    "smart_crop": crop_summaries.get(clip.rank),
                }
                for clip, output_path in zip(clips, output_files)
            ],
        },
    )

    if args.cleanup:
        logger.info("Removing temporary source/audio files...")
        shutil.rmtree(work_dir, ignore_errors=True)

    logger.info("Done. %d vertical clip(s) saved to:", len(output_files))
    for clip, output_path in zip(clips, output_files):
        logger.info("  #%d %s", clip.rank, output_path)
    logger.info("Manifest: %s", manifest_path)
    _report_progress(
        progress_callback,
        100,
        "finalizing",
        "Engine work complete.",
    )
    return run_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="engine.py",
        description=(
            "Download a YouTube video, transcribe word-level audio with Groq, "
            "select complete viral arcs with DeepSeek, follow the active speaker, "
            "and render hook-bannered 9:16 MP4s with clean phrase captions."
        ),
    )
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument(
        "--num-clips",
        type=int,
        default=3,
        help="Number of clips to generate (default: 3).",
    )
    parser.add_argument(
        "--clip-seconds",
        type=float,
        default=90.0,
        help="Maximum clip length in seconds (default: 90).",
    )
    parser.add_argument(
        "--min-clip-seconds",
        type=float,
        default=30.0,
        help="Minimum clip length in seconds (default: 30; capped by --clip-seconds).",
    )
    parser.add_argument(
        "--language",
        default=None,
        help="Optional ISO language code for transcription, e.g. en. Auto-detected otherwise.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Exact output directory. Defaults to backend/outputs/<title>_<video-id>.",
    )
    parser.add_argument(
        "--font",
        default=None,
        help="Subtitle font family (default: SUBTITLE_FONT or Arial Black).",
    )
    parser.add_argument(
        "--font-size",
        type=int,
        default=None,
        help="Subtitle font size in the 1080x1920 coordinate space (default 88).",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=30,
        help="Output frame rate (default: 30).",
    )
    parser.add_argument(
        "--no-face-tracking",
        dest="face_tracking",
        action="store_false",
        default=True,
        help="Disable active-speaker face tracking and use a centered crop.",
    )
    parser.add_argument(
        "--face-detector",
        choices=("auto", "mediapipe", "opencv"),
        default="auto",
        help="Face detector backend (default: auto, with OpenCV fallback).",
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Delete downloaded source and intermediate audio after a successful run.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable verbose logs, including FFmpeg commands.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"ClipForge AI engine {VERSION}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.debug)
    try:
        run_pipeline(args)
        return 0
    except EngineError as exc:
        logger.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        logger.error("Interrupted.")
        return 130
    except Exception:
        logger.exception("Unexpected engine failure.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
