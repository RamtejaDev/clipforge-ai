"""Shared backend configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
OUTPUTS_DIR = BACKEND_DIR / "outputs"

load_dotenv(BACKEND_DIR / ".env")

PACK_PRICE_PAISE = 4_900
PACK_CURRENCY = "INR"


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _env_float(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _env_csv(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name)
    if not raw:
        return default
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or default


@dataclass(frozen=True)
class Settings:
    environment: str
    data_dir: Path
    jobs_db_path: Path
    jobs_dir: Path
    cors_origins: tuple[str, ...]
    razorpay_key_id: str | None
    razorpay_key_secret: str | None
    razorpay_webhook_secret: str | None
    razorpay_base_url: str
    price_paise: int
    currency: str
    max_concurrent_jobs: int
    engine_num_clips: int
    engine_clip_seconds: float
    engine_min_clip_seconds: float
    engine_fps: int
    default_language: str | None

    @property
    def razorpay_configured(self) -> bool:
        return bool(self.razorpay_key_id and self.razorpay_key_secret)

    @property
    def razorpay_webhook_configured(self) -> bool:
        return bool(self.razorpay_webhook_secret)

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @classmethod
    def from_env(
        cls,
        *,
        data_dir: Path | None = None,
        environment: str | None = None,
    ) -> Settings:
        configured_data_dir = (
            (os.getenv("CLIPFORGE_DATA_DIR") or "").strip() or None
        )
        resolved_data_dir = (
            data_dir
            or (Path(configured_data_dir) if configured_data_dir else DATA_DIR)
        ).expanduser().resolve()
        language = (os.getenv("ENGINE_LANGUAGE") or "").strip() or None
        key_id = (os.getenv("RAZORPAY_KEY_ID") or "").strip() or None
        key_secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip() or None
        webhook_secret = (
            os.getenv("RAZORPAY_WEBHOOK_SECRET") or ""
        ).strip() or None

        return cls(
            environment=(
                environment
                or (os.getenv("ENVIRONMENT") or "development").strip().lower()
            ),
            data_dir=resolved_data_dir,
            jobs_db_path=resolved_data_dir / "clipforge.db",
            jobs_dir=resolved_data_dir / "jobs",
            cors_origins=_env_csv(
                "CORS_ORIGINS",
                (
                    "http://localhost:3000",
                    "http://127.0.0.1:3000",
                ),
            ),
            razorpay_key_id=key_id,
            razorpay_key_secret=key_secret,
            razorpay_webhook_secret=webhook_secret,
            razorpay_base_url=(
                os.getenv("RAZORPAY_BASE_URL") or "https://api.razorpay.com/v1"
            ).rstrip("/"),
            price_paise=PACK_PRICE_PAISE,
            currency=PACK_CURRENCY,
            max_concurrent_jobs=_env_int("MAX_CONCURRENT_JOBS", 1, 1, 4),
            engine_num_clips=3,
            engine_clip_seconds=_env_float(
                "ENGINE_CLIP_SECONDS", 90.0, 30.0, 180.0
            ),
            engine_min_clip_seconds=_env_float(
                "ENGINE_MIN_CLIP_SECONDS", 30.0, 20.0, 120.0
            ),
            engine_fps=_env_int("ENGINE_FPS", 30, 15, 60),
            default_language=language,
        )
