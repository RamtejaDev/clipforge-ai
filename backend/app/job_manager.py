"""Async job queue and media preparation for ClipForge AI."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import sys
import traceback
from argparse import Namespace
from pathlib import Path
from typing import Any

from .config import BACKEND_DIR, Settings
from .store import TERMINAL_STATUSES, JobStore

logger = logging.getLogger("clipforge.jobs")

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import engine


class JobProcessingError(RuntimeError):
    """A pipeline failure that can be shown to the customer."""


def _watermark_ass(font_family: str) -> str:
    font = (font_family or "Arial Black").replace(",", " ").strip() or "Arial Black"
    return f"""[Script Info]
Title: ClipForge AI Preview Watermark
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Watermark,{font},22,&H78FFFFFF,&H78FFFFFF,&H90000000,&H00000000,-1,0,0,0,100,100,1,0,1,1,1,7,28,28,28,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,9:59:59.99,Watermark,,0,0,0,,ClipForge AI
"""


def render_preview_poster(
    *,
    preview_path: Path,
    poster_path: Path,
    tools: engine.Tools,
) -> None:
    engine.run_command(
        [
            tools.ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-ss",
            "0.4",
            "-i",
            preview_path,
            "-frames:v",
            "1",
            "-vf",
            "scale=540:960:flags=lanczos",
            "-q:v",
            "3",
            poster_path.name,
        ],
        cwd=poster_path.parent,
        timeout=120,
        description="Preview poster render",
    )
    if not poster_path.is_file() or poster_path.stat().st_size == 0:
        raise JobProcessingError("Preview poster generation produced an empty image.")


def render_watermarked_preview(
    *,
    clean_path: Path,
    preview_path: Path,
    previews_dir: Path,
    watermark_file: Path,
    tools: engine.Tools,
) -> None:
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    filter_string = (
        "setpts=PTS-STARTPTS,"
        "scale=720:1280:flags=lanczos,"
        f"subtitles={watermark_file.name}"
    )
    engine.run_command(
        [
            tools.ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-i",
            clean_path,
            "-vf",
            filter_string,
            "-af",
            "asetpts=PTS-STARTPTS",
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-profile:v",
            "high",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-fps_mode",
            "cfr",
            "-c:a",
            "aac",
            "-aac_coder",
            "fast",
            "-b:a",
            "128k",
            "-ar",
            "48000",
            "-async",
            "1",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            preview_path.name,
        ],
        cwd=previews_dir,
        timeout=900,
        description="Watermarked preview render",
    )
    if not preview_path.is_file() or preview_path.stat().st_size == 0:
        raise JobProcessingError("Preview generation produced an empty video.")


class JobManager:
    def __init__(self, store: JobStore, settings: Settings) -> None:
        self.store = store
        self.settings = settings
        self.queue: asyncio.Queue[str] = asyncio.Queue()
        self._workers: list[asyncio.Task[None]] = []
        self._started = False

    async def start(self) -> None:
        if self._started:
            return
        self._started = True
        self.settings.jobs_dir.mkdir(parents=True, exist_ok=True)

        queued_jobs = self.store.recover_interrupted_jobs()
        for job_id in queued_jobs:
            self.queue.put_nowait(job_id)
        if queued_jobs:
            logger.info("Requeued %d job(s) after restart.", len(queued_jobs))

        for worker_index in range(self.settings.max_concurrent_jobs):
            task = asyncio.create_task(
                self._worker(worker_index + 1),
                name=f"clipforge-worker-{worker_index + 1}",
            )
            self._workers.append(task)
        logger.info(
            "Job queue started with %d worker(s).",
            self.settings.max_concurrent_jobs,
        )

    async def stop(self) -> None:
        self._started = False
        for task in self._workers:
            task.cancel()
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()

    async def enqueue(self, job_id: str) -> None:
        await self.queue.put(job_id)

    async def _worker(self, worker_number: int) -> None:
        while True:
            try:
                job_id = await self.queue.get()
            except asyncio.CancelledError:
                return

            try:
                job = self.store.get_job(job_id)
                if job is None:
                    logger.warning("Worker %d received unknown job %s.", worker_number, job_id)
                    continue
                if job["status"] in TERMINAL_STATUSES:
                    continue
                await self._process_job(job)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Worker %d hit an unexpected queue error.", worker_number)
            finally:
                self.queue.task_done()

    async def _process_job(self, job: dict[str, Any]) -> None:
        job_id = str(job["id"])
        self.store.mark_processing(job_id)
        logger.info("Processing job %s.", job_id)

        try:
            result = await asyncio.to_thread(self._run_job, job)
            self.store.mark_completed(
                job_id,
                title=str(result["title"]),
                output_dir=str(self.settings.jobs_dir / job_id),
                result=result,
            )
            logger.info("Job %s completed with %d clip(s).", job_id, len(result["clips"]))
        except asyncio.CancelledError:
            logger.warning("Job %s was cancelled during shutdown.", job_id)
            raise
        except Exception as exc:  # noqa: BLE001 - background jobs must fail closed.
            logger.error(
                "Job %s failed: %s\n%s",
                job_id,
                exc,
                traceback.format_exc(limit=8),
            )
            message = (
                str(exc).strip()[:1_000]
                if isinstance(exc, (JobProcessingError, engine.EngineError))
                else "An unexpected processing error occurred."
            )
            self.store.mark_failed(
                job_id,
                error=message,
                message="We couldn't finish this video. Please try again.",
            )

    def _run_job(self, job: dict[str, Any]) -> dict[str, Any]:
        job_id = str(job["id"])
        job_dir = self.settings.jobs_dir / job_id
        output_dir = job_dir / "outputs"
        previews_dir = job_dir / "previews"
        job_dir.mkdir(parents=True, exist_ok=True)
        previews_dir.mkdir(parents=True, exist_ok=True)

        local_source = job_dir / "source.mp4"
        if not local_source.is_file():
            local_source = None
        local_title: str | None = None
        if local_source is not None:
            try:
                source_meta = json.loads(
                    (job_dir / "source.json").read_text(encoding="utf-8")
                )
                original_name = str(source_meta.get("original_filename") or "").strip()
            except (OSError, ValueError, TypeError):
                original_name = ""
            if original_name:
                local_title = Path(original_name).stem or None

        def report(percent: int, stage: str, message: str) -> None:
            # Reserve the last portion of the bar for preview generation.
            mapped = min(82, round(percent * 0.82))
            self.store.update_progress(
                job_id,
                progress=mapped,
                stage=stage,
                message=message,
            )

        args = Namespace(
            url=str(job["youtube_url"]),
            num_clips=self.settings.engine_num_clips,
            clip_seconds=self.settings.engine_clip_seconds,
            min_clip_seconds=self.settings.engine_min_clip_seconds,
            language=job.get("language") or self.settings.default_language,
            output_dir=output_dir,
            font=os.getenv("SUBTITLE_FONT") or "Arial Black",
            font_size=None,
            fps=self.settings.engine_fps,
            face_tracking=True,
            face_detector=os.getenv("FACE_DETECTOR_BACKEND") or "auto",
            cleanup=True,
            debug=False,
        )

        run_dir = engine.run_pipeline(
            args,
            progress_callback=report,
            local_source=local_source,
            local_title=local_title,
        )
        manifest_path = run_dir / "manifest.json"
        if not manifest_path.is_file():
            raise JobProcessingError("The engine did not produce a manifest.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        source = manifest.get("source") or {}
        title = str(source.get("title") or job.get("title") or "Your video")
        manifest_clips = manifest.get("clips") or []
        if not isinstance(manifest_clips, list) or not manifest_clips:
            raise JobProcessingError("The engine did not produce any clips.")

        tools = engine.locate_tools()
        watermark_path = previews_dir / "watermark.ass"
        watermark_path.write_text(
            _watermark_ass(os.getenv("SUBTITLE_FONT") or "Arial Black"),
            encoding="utf-8",
        )

        clip_count = len(manifest_clips)
        result_clips: list[dict[str, Any]] = []
        run_dir_resolved = run_dir.resolve()

        for index, clip_data in enumerate(manifest_clips, start=1):
            rank = int(clip_data.get("rank") or index)
            clean_name = str(clip_data.get("file") or "")
            clean_path = (run_dir / clean_name).resolve()
            if (
                not clean_name
                or not clean_path.is_file()
                or not clean_path.is_relative_to(run_dir_resolved)
            ):
                raise JobProcessingError(f"Rendered clip {rank} is missing.")
            if clean_path.stat().st_size == 0:
                raise JobProcessingError(f"Rendered clip {rank} is empty.")

            self.store.update_progress(
                job_id,
                progress=85 + round(((index - 1) / clip_count) * 10),
                stage="previews",
                message=f"Adding the preview watermark to clip {index} of {clip_count}...",
            )
            preview_path = previews_dir / f"clip_{rank:02d}_preview.mp4"
            render_watermarked_preview(
                clean_path=clean_path,
                preview_path=preview_path,
                previews_dir=previews_dir,
                watermark_file=watermark_path,
                tools=tools,
            )
            poster_path = previews_dir / f"clip_{rank:02d}_poster.jpg"
            render_preview_poster(
                preview_path=preview_path,
                poster_path=poster_path,
                tools=tools,
            )

            result_clips.append(
                {
                    "index": rank,
                    "title": str(clip_data.get("title") or f"Clip {rank}"),
                    "hook": str(clip_data.get("hook") or ""),
                    "reason": str(clip_data.get("reason") or ""),
                    "duration": float(clip_data.get("duration") or 0),
                    "virality_score": float(clip_data.get("virality_score") or 0),
                    "hook_headline": str(
                        clip_data.get("hook_headline")
                        or clip_data.get("title")
                        or ""
                    ),
                    "preview_file": preview_path.relative_to(job_dir).as_posix(),
                    "poster_file": poster_path.relative_to(job_dir).as_posix(),
                    "clean_file": clean_path.relative_to(job_dir).as_posix(),
                    "clean_filename": clean_path.name,
                }
            )

        if local_source is not None:
            # The uploaded master is no longer needed once previews exist.
            local_source.unlink(missing_ok=True)
            (job_dir / "source.json").unlink(missing_ok=True)

        self.store.update_progress(
            job_id,
            progress=98,
            stage="finalizing",
            message="Finalizing your download package...",
        )

        return {
            "title": title,
            "source_duration": float(source.get("duration") or 0),
            "language": manifest.get("transcript", {}).get("language"),
            "clips": result_clips,
            "preview_watermarked": True,
        }

    def cleanup_job_files(self, job_id: str) -> None:
        """Remove all generated files for a job (used by future retention jobs)."""
        job_dir = (self.settings.jobs_dir / job_id).resolve()
        if job_dir.is_relative_to(self.settings.jobs_dir.resolve()):
            shutil.rmtree(job_dir, ignore_errors=True)
