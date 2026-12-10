"""SQLite-backed job state for the ClipForge API.

The queue itself lives in memory, while every state transition is persisted here.
That keeps API reads fast and lets queued jobs survive a process restart.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

JOB_QUEUED = "queued"
JOB_PROCESSING = "processing"
JOB_COMPLETED = "completed"
JOB_FAILED = "failed"
TERMINAL_STATUSES = frozenset({JOB_COMPLETED, JOB_FAILED})


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def hash_access_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class JobStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize(self) -> None:
        with self._lock, self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    access_token_hash TEXT NOT NULL,
                    youtube_url TEXT NOT NULL,
                    language TEXT,
                    status TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    message TEXT NOT NULL DEFAULT '',
                    progress INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    title TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    output_dir TEXT,
                    result_json TEXT,
                    payment_status TEXT NOT NULL DEFAULT 'unpaid',
                    razorpay_order_id TEXT,
                    razorpay_payment_id TEXT,
                    amount_paise INTEGER NOT NULL,
                    currency TEXT NOT NULL,
                    paid_at TEXT
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_status_created "
                "ON jobs(status, created_at)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_jobs_razorpay_order "
                "ON jobs(razorpay_order_id) WHERE razorpay_order_id IS NOT NULL"
            )

    def _row_to_job(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        job = dict(row)
        raw_result = job.pop("result_json", None)
        try:
            job["result"] = json.loads(raw_result) if raw_result else None
        except json.JSONDecodeError:
            job["result"] = None
        return job

    def create_job(
        self,
        *,
        job_id: str,
        access_token: str,
        youtube_url: str,
        language: str | None,
        amount_paise: int,
        currency: str,
    ) -> dict[str, Any]:
        now = utc_now()
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO jobs (
                    id, access_token_hash, youtube_url, language, status, stage,
                    message, progress, created_at, updated_at, amount_paise, currency
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    hash_access_token(access_token),
                    youtube_url,
                    language,
                    JOB_QUEUED,
                    "queued",
                    "Queued. Waiting for a render worker...",
                    0,
                    now,
                    now,
                    amount_paise,
                    currency,
                ),
            )
        job = self.get_job(job_id)
        if job is None:
            raise RuntimeError("Job was created but could not be read back.")
        return job

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE id = ?",
                (job_id,),
            ).fetchone()
        return self._row_to_job(row)

    def get_job_by_razorpay_order(self, order_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE razorpay_order_id = ?",
                (order_id,),
            ).fetchone()
        return self._row_to_job(row)

    def token_matches(self, job: dict[str, Any], token: str | None) -> bool:
        if not token:
            return False
        expected = str(job.get("access_token_hash") or "")
        return hmac.compare_digest(expected, hash_access_token(token))

    def mark_processing(self, job_id: str) -> None:
        now = utc_now()
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET status = ?, stage = ?, message = ?, progress = MAX(progress, 1),
                    started_at = COALESCE(started_at, ?), updated_at = ?
                WHERE id = ? AND status IN (?, ?)
                """,
                (
                    JOB_PROCESSING,
                    "starting",
                    "Starting the ClipForge engine...",
                    now,
                    now,
                    job_id,
                    JOB_QUEUED,
                    JOB_PROCESSING,
                ),
            )

    def update_progress(
        self,
        job_id: str,
        *,
        progress: int,
        stage: str,
        message: str,
    ) -> None:
        bounded = max(0, min(99, int(progress)))
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET progress = MAX(progress, ?), stage = ?, message = ?, updated_at = ?
                WHERE id = ? AND status = ?
                """,
                (
                    bounded,
                    stage,
                    message,
                    utc_now(),
                    job_id,
                    JOB_PROCESSING,
                ),
            )

    def mark_completed(
        self,
        job_id: str,
        *,
        title: str,
        output_dir: str,
        result: dict[str, Any],
    ) -> None:
        now = utc_now()
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET status = ?, stage = ?, message = ?, progress = 100,
                    title = ?, output_dir = ?, result_json = ?, error = NULL,
                    completed_at = ?, updated_at = ?
                WHERE id = ? AND status = ?
                """,
                (
                    JOB_COMPLETED,
                    "completed",
                    "Your three Reels are ready.",
                    title,
                    output_dir,
                    json.dumps(result, ensure_ascii=False),
                    now,
                    now,
                    job_id,
                    JOB_PROCESSING,
                ),
            )

    def mark_failed(
        self,
        job_id: str,
        *,
        error: str,
        message: str = "Processing failed. Please try another video.",
    ) -> None:
        now = utc_now()
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET status = ?, stage = ?, message = ?, error = ?, updated_at = ?,
                    completed_at = ?
                WHERE id = ? AND status IN (?, ?)
                """,
                (
                    JOB_FAILED,
                    "failed",
                    message,
                    error[:2_000],
                    now,
                    now,
                    job_id,
                    JOB_QUEUED,
                    JOB_PROCESSING,
                ),
            )

    def set_razorpay_order(self, job_id: str, order_id: str) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET razorpay_order_id = ?, updated_at = ?
                WHERE id = ? AND payment_status = 'unpaid'
                """,
                (order_id, utc_now(), job_id),
            )

    def mark_paid(
        self,
        job_id: str,
        *,
        order_id: str,
        payment_id: str,
        amount_paise: int,
        currency: str,
    ) -> dict[str, Any] | None:
        now = utc_now()
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET payment_status = 'paid', razorpay_order_id = ?,
                    razorpay_payment_id = ?, amount_paise = ?, currency = ?,
                    paid_at = COALESCE(paid_at, ?), updated_at = ?
                WHERE id = ? AND payment_status != 'paid'
                """,
                (
                    order_id,
                    payment_id,
                    amount_paise,
                    currency,
                    now,
                    now,
                    job_id,
                ),
            )
        return self.get_job(job_id)

    def recover_interrupted_jobs(self) -> list[str]:
        """Fail jobs abandoned by a previous process and return queued work."""
        now = utc_now()
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                UPDATE jobs
                SET status = ?, stage = ?, message = ?, error = ?, updated_at = ?
                WHERE status = ?
                """,
                (
                    JOB_FAILED,
                    "failed",
                    "The server restarted while this job was processing. Please retry.",
                    "Job interrupted by server restart.",
                    now,
                    JOB_PROCESSING,
                ),
            )
            rows = connection.execute(
                "SELECT id FROM jobs WHERE status = ? ORDER BY created_at ASC",
                (JOB_QUEUED,),
            ).fetchall()
        return [str(row["id"]) for row in rows]
