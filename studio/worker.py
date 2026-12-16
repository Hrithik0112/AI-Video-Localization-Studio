import fcntl
import logging
import sqlite3
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from pydantic import TypeAdapter

from studio.lipsync import run_sync
from studio.local_lipsync import run_local
from studio.media import SegmentTimingError, extract_speech, inspect_source, media_command
from studio.models import Segment, SourceSegment, StudioError, Transcript
from studio.pipeline import check_segment_timing, render, transcribe, translate
from studio.store import claim_job, data_root, database, initialize, job_directory, project_directory, report

SOURCE_SEGMENTS = TypeAdapter(list[SourceSegment])
log = logging.getLogger(__name__)


def prepare(job: sqlite3.Row, source: Path, duration_ms: int) -> list[Segment]:
    directory = source.parent
    speech = directory / "speech.wav"
    cached = directory / "source-segments.json"
    preview = directory / "preview.mp4"
    if not cached.is_file() or not preview.is_file():
        report(job["id"], "extracting", 10)
        with tempfile.TemporaryDirectory(prefix=".prepare-", dir=directory) as path:
            temporary = Path(path)
            if not preview.is_file():
                _, video_index = inspect_source(source)
                media_command(
                    "ffmpeg", "-v", "error", "-i", str(source), "-map", f"0:{video_index}",
                    "-map", "0:a:0", "-vf",
                    "scale='min(1280,iw)':'min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
                    "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-movflags", "+faststart", str(temporary / "preview.mp4"),
                )
                (temporary / "preview.mp4").replace(preview)
            if not speech.is_file() and not cached.is_file():
                extract_speech(source, temporary / "speech.wav", duration_ms)
                (temporary / "speech.wav").replace(speech)
            if not cached.is_file():
                report(job["id"], "transcribing", 35)
                extracted = transcribe(speech, duration_ms)
                interim = temporary / "source-segments.json"
                interim.write_bytes(SOURCE_SEGMENTS.dump_json(extracted))
                interim.replace(cached)

    report(job["id"], "translating", 75)
    source_segments = SOURCE_SEGMENTS.validate_json(cached.read_bytes())
    return translate(
        source_segments, job["language"], source, duration_ms,
        voice=job["voice"], cache_dir=directory / "segment-audio",
    ).segments


def run_job(job: sqlite3.Row) -> None:
    project_id = job["project_id"]
    source = project_directory(project_id) / "source.mp4"
    with database() as db:
        duration_ms = db.execute("SELECT duration_ms FROM projects WHERE id = ?", (project_id,)).fetchone()[0]

    segments = None
    timing = None
    if job["kind"] == "prepare":
        segments = prepare(job, source, duration_ms)
    elif job["kind"] in {"dub", "timing"}:
        target = job_directory(job["id"])
        if not target.is_dir():
            with database() as db:
                rows = db.execute(
                    "SELECT * FROM segments WHERE project_id = ? ORDER BY start_ms", (project_id,)
                ).fetchall()
            transcript = Transcript(
                source_video=source,
                duration_ms=duration_ms,
                language=job["language"],
                segments=[Segment.model_validate(dict(row)) for row in rows],
            )
            cache_dir = source.parent / "segment-audio"
            if job["kind"] == "timing":
                index = next((index for index, row in enumerate(rows) if row["id"] == job["timing_segment_id"]), None)
                if index is None:
                    raise StudioError("The selected line is no longer in the transcript.")
                report(job["id"], "checking_timing", 5)
                timing = check_segment_timing(transcript, job["voice"], index, job["timing_text"], cache_dir)
            else:
                report(job["id"], "synthesizing", 5)
                render(
                    transcript,
                    target,
                    job["voice"],
                    report=lambda stage, progress: report(job["id"], stage, progress),
                    keep_audio=True,
                    cache_dir=cache_dir,
                    regenerate_segment=next(
                        (number for number, row in enumerate(rows, start=1)
                         if row["id"] == job["regenerate_segment_id"]),
                        None,
                    ),
                )
    elif job["kind"] == "sync":
        run_sync(job, duration_ms)
    elif job["kind"] == "local":
        run_local(job, duration_ms)
    else:
        report(job["id"], "lipsyncing", 60)
        if not (job_directory(job["dub_id"]) / "dubbed.mp4").is_file():
            raise StudioError("The dubbed file is missing. Generate a new dub before running the mock.")
        # The mock points at the existing dub so it cannot be mistaken for transformed media.

    with database(write=True) as db:
        if segments is not None:
            db.execute("DELETE FROM segments WHERE project_id = ?", (project_id,))
            db.executemany(
                """INSERT INTO segments (id, project_id, start_ms, end_ms, source_text, translated_text)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                [
                    (uuid4().hex, project_id, segment.start_ms, segment.end_ms,
                     segment.source_text, segment.translated_text)
                    for segment in segments
                ],
            )
        stage = "awaiting_review" if job["kind"] == "prepare" else "completed"
        if timing is not None:
            db.execute(
                """UPDATE jobs SET timing_spoken_ms = ?, timing_window_ms = ?, timing_fitted_ms = ?
                   WHERE id = ?""",
                (*timing, job["id"]),
            )
        db.execute(
            """UPDATE jobs SET stage = ?, status = 'completed', progress = 100,
               updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (stage, job["id"]),
        )


def work() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    initialize()
    with (data_root() / "worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("A worker is already running for this data directory.")
        with database(write=True) as db:
            db.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running'")
        log.info("Worker ready. Waiting for jobs.")
        while True:
            job = claim_job()
            if job is None:
                time.sleep(0.5)
                continue
            try:
                log.info("Running %s job %s", job["kind"], job["id"])
                run_job(job)
            except Exception as error:
                if isinstance(error, StudioError):
                    log.warning("Job %s failed: %s", job["id"], error)
                else:
                    log.exception("Job %s failed", job["id"])
                timing = (
                    (error.number, error.spoken_ms, error.window_ms, error.fitted_ms)
                    if isinstance(error, SegmentTimingError) else (None, None, None, None)
                )
                with database(write=True) as db:
                    db.execute(
                        """UPDATE jobs SET status = 'failed', error = ?, timing_segment_number = ?,
                           timing_spoken_ms = ?, timing_window_ms = ?, timing_fitted_ms = ?,
                           updated_at = CURRENT_TIMESTAMP
                           WHERE id = ?""",
                        (str(error)[:1500], *timing, job["id"]),
                    )


if __name__ == "__main__":
    try:
        work()
    except KeyboardInterrupt:
        pass
