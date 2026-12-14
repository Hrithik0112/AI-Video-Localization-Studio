import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

JOB_SCHEMA = """
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    kind TEXT NOT NULL CHECK (kind IN ('prepare', 'dub', 'mock', 'local', 'sync', 'timing')),
    revision INTEGER NOT NULL,
    language TEXT NOT NULL,
    voice TEXT NOT NULL,
    dub_id TEXT REFERENCES {table}(id),
    status TEXT NOT NULL DEFAULT 'queued',
    stage TEXT NOT NULL DEFAULT 'queued',
    progress INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    submission_started INTEGER NOT NULL DEFAULT 0,
    provider_job_id TEXT,
    provider_terminal INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    regenerate_segment_id TEXT,
    timing_segment_number INTEGER,
    timing_spoken_ms INTEGER,
    timing_window_ms INTEGER,
    timing_fitted_ms INTEGER,
    timing_segment_id TEXT,
    timing_text TEXT
"""


def data_root() -> Path:
    default = Path(__file__).resolve().parent.parent / ".studio-data"
    return Path(os.environ.get("STUDIO_DATA_DIR", default)).resolve()


@contextmanager
def database(*, write: bool = False) -> Iterator[sqlite3.Connection]:
    db = sqlite3.connect(data_root() / "studio.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def initialize() -> None:
    data_root().mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                duration_ms INTEGER NOT NULL,
                language TEXT NOT NULL,
                voice TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS segments (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id),
                start_ms INTEGER NOT NULL,
                end_ms INTEGER NOT NULL,
                source_text TEXT NOT NULL,
                translated_text TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS segments_by_project ON segments(project_id, start_ms);
        """)
        db.execute("BEGIN IMMEDIATE")
        db.execute(f"CREATE TABLE IF NOT EXISTS jobs ({JOB_SCHEMA.format(table='jobs')})")
        columns = {column["name"] for column in db.execute("PRAGMA table_info(jobs)")}
        if "timing_text" not in columns:
            # Rebuild the CHECK constraint while preserving IDs, references, and queue order.
            db.execute(f"CREATE TABLE jobs_next ({JOB_SCHEMA.format(table='jobs_next')})")
            new_columns = [column["name"] for column in db.execute("PRAGMA table_info(jobs_next)")]
            retained = ", ".join(["rowid", *(name for name in new_columns if name in columns)])
            db.execute(f"INSERT INTO jobs_next ({retained}) SELECT {retained} FROM jobs")
            db.execute("DROP TABLE jobs")
            db.execute("ALTER TABLE jobs_next RENAME TO jobs")
        db.execute("CREATE INDEX IF NOT EXISTS jobs_by_project ON jobs(project_id)")
        db.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS one_active_job_per_project ON jobs(project_id)
            WHERE status IN ('queued', 'running')
        """)


def project_directory(project_id: str) -> Path:
    return data_root() / "projects" / project_id


def job_directory(job_id: str) -> Path:
    return data_root() / "jobs" / job_id


def enqueue(
    db: sqlite3.Connection,
    project: sqlite3.Row,
    kind: str,
    dub_id: str | None = None,
    *,
    regenerate_segment_id: str | None = None,
    timing_segment_id: str | None = None,
    timing_text: str | None = None,
) -> str:
    job_id = uuid4().hex
    db.execute(
        """INSERT INTO jobs (id, project_id, kind, revision, language, voice, dub_id, regenerate_segment_id,
                            timing_segment_id, timing_text)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (job_id, project["id"], kind, project["revision"], project["language"], project["voice"],
         dub_id, regenerate_segment_id, timing_segment_id, timing_text),
    )
    return job_id


def claim_job() -> sqlite3.Row | None:
    with database(write=True) as db:
        job = db.execute(
            "SELECT * FROM jobs WHERE status = 'queued' ORDER BY rowid LIMIT 1"
        ).fetchone()
        if job:
            db.execute(
                "UPDATE jobs SET status = 'running', stage = 'queued', progress = 0, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (job["id"],),
            )
        return job


def report(job_id: str, stage: str, progress: int) -> None:
    with database(write=True) as db:
        db.execute(
            """UPDATE jobs SET stage = ?, progress = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (stage, progress, job_id),
        )
