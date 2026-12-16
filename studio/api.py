import logging
import os
import shutil
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from studio.local_lipsync import local_available
from studio.media import inspect_source
from studio.models import LANGUAGES, Segment, StudioError
from studio.store import database, enqueue, initialize, job_directory, project_directory

UPLOAD_LIMIT = 100 * 1024 * 1024
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    initialize()
    yield


app = FastAPI(title="AI Video Localization Studio", lifespan=lifespan)


class LanguageChange(BaseModel):
    language: str
    voice: str | None = None
    revision: int = Field(ge=1)


class VoiceChange(BaseModel):
    voice: str
    revision: int = Field(ge=1)


class ProjectRename(BaseModel):
    name: str = Field(max_length=255)

    @field_validator("name", mode="before")
    @classmethod
    def normalize(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Enter a project name.")
        return Segment.normalize_text(value)


class SegmentEdit(BaseModel):
    translated_text: str = Field(max_length=1_500)

    @field_validator("translated_text")
    @classmethod
    def normalize(cls, value: str) -> str:
        return Segment.normalize_text(value)


class SegmentChange(SegmentEdit):
    revision: int = Field(ge=1)


class IdentifiedEdit(SegmentEdit):
    id: str


class TranscriptChange(BaseModel):
    revision: int = Field(ge=1)
    segments: list[IdentifiedEdit] = Field(min_length=1)


class Revision(BaseModel):
    revision: int = Field(ge=1)


class Generate(Revision):
    segment_id: str | None = None


class TimingCheck(SegmentEdit, Revision):
    pass


class LipSync(Revision):
    provider: Literal["mock", "local", "sync"]
    consent: bool = False


def project_row(db: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    project = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if project is None:
        raise HTTPException(404, "Project not found.")
    return project


def job_row(db: sqlite3.Connection, job_id: str) -> sqlite3.Row:
    job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if job is None:
        raise HTTPException(404, "Job not found.")
    return job


def assert_editable(db: sqlite3.Connection, project: sqlite3.Row, revision: int) -> None:
    if revision != project["revision"]:
        raise HTTPException(409, "The project changed. Reload it before making another edit.")
    if db.execute(
        "SELECT 1 FROM jobs WHERE project_id = ? AND status IN ('queued', 'running')",
        (project["id"],),
    ).fetchone():
        raise HTTPException(409, "Wait for the current job to finish.")


def voice_for(language: str, voice: str | None) -> str:
    if language not in LANGUAGES:
        raise HTTPException(422, "Choose a supported target language.")
    voices = LANGUAGES[language].voices
    if voice is not None and voice not in voices:
        raise HTTPException(422, "Choose a voice that supports the target language.")
    return voice or voices[0]


def latest_artifacts(db: sqlite3.Connection, project: sqlite3.Row) -> list[dict]:
    rows = db.execute(
        """SELECT j.id, j.kind, j.revision, j.language, j.voice, j.dub_id
           FROM jobs j
           WHERE j.project_id = ? AND j.status = 'completed' AND j.kind NOT IN ('prepare', 'timing')
             AND j.rowid = (SELECT MAX(other.rowid) FROM jobs other
                            WHERE other.project_id = j.project_id AND other.kind = j.kind
                              AND other.status = 'completed')
           ORDER BY j.revision DESC, j.rowid DESC""",
        (project["id"],),
    )
    artifacts = list(rows)
    current_dub = next(
        (row["id"] for row in artifacts if row["kind"] == "dub" and row["revision"] == project["revision"]),
        None,
    )
    return [
        dict(row) | {
            "stale": row["revision"] != project["revision"]
            or (row["dub_id"] is not None and row["dub_id"] != current_dub)
        }
        for row in artifacts
    ]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/options")
def options() -> dict:
    return {
        "languages": [
            {"id": code, "name": language.name, "voices": language.voices}
            for code, language in LANGUAGES.items()
        ],
        "sync_enabled": bool(os.environ.get("SYNC_API_KEY")),
        "local_lipsync_enabled": local_available(),
        "upload_limit_mb": UPLOAD_LIMIT // (1024 * 1024),
    }


@app.get("/projects")
def projects() -> list[dict]:
    with database() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT id, name, language, duration_ms, created_at FROM projects ORDER BY rowid DESC"
            )
        ]


@app.post("/projects", status_code=201)
def upload(file: UploadFile = File(), language: str = Form(), voice: str | None = Form(None)) -> dict:
    selected_voice = voice_for(language, voice)
    name = Path(file.filename or "").name
    if Path(name).suffix.lower() != ".mp4":
        raise HTTPException(422, "Choose an MP4 video.")

    project_id = uuid4().hex
    directory = project_directory(project_id)
    directory.mkdir(parents=True)
    source = directory / "source.mp4"
    try:
        with source.open("xb") as target:
            size = 0
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > UPLOAD_LIMIT:
                    raise HTTPException(413, "Choose a video smaller than 100 MB.")
                target.write(chunk)
        try:
            duration_ms, _ = inspect_source(source)
        except StudioError as error:
            raise HTTPException(422, str(error)) from error
        with database(write=True) as db:
            db.execute(
                "INSERT INTO projects (id, name, duration_ms, language, voice) VALUES (?, ?, ?, ?, ?)",
                (project_id, name, duration_ms, language, selected_voice),
            )
            job_id = enqueue(db, project_row(db, project_id), "prepare")
    except Exception:
        shutil.rmtree(directory)
        raise
    return {"id": project_id, "job_id": job_id}


@app.get("/projects/{project_id}")
def project_detail(project_id: str) -> dict:
    with database() as db:
        db.execute("BEGIN")
        project = project_row(db, project_id)
        job = db.execute(
            """SELECT * FROM jobs WHERE project_id = ?
                 AND (kind != 'timing' OR status IN ('queued', 'running'))
               ORDER BY (status IN ('queued', 'running')) DESC, rowid DESC LIMIT 1""",
            (project_id,),
        ).fetchone()
        segments = db.execute(
            "SELECT * FROM segments WHERE project_id = ? ORDER BY start_ms", (project_id,)
        ).fetchall()
        timing_checks = db.execute(
            """SELECT timing_segment_id, timing_text, status, error,
                      timing_spoken_ms, timing_window_ms, timing_fitted_ms
               FROM jobs WHERE rowid IN (
                   SELECT MAX(rowid) FROM jobs WHERE project_id = ? AND revision = ? AND kind = 'timing'
                   GROUP BY timing_segment_id
               )""",
            (project_id, project["revision"]),
        ).fetchall()
        return dict(project) | {
            "job": dict(job) if job else None,
            "segments": [dict(segment) for segment in segments],
            "artifacts": latest_artifacts(db, project),
            "timing_checks": [dict(check) for check in timing_checks],
        }


@app.patch("/projects/{project_id}")
def rename_project(project_id: str, data: ProjectRename) -> dict:
    with database(write=True) as db:
        project_row(db, project_id)
        db.execute("UPDATE projects SET name = ? WHERE id = ?", (data.name, project_id))
        return {"id": project_id, "name": data.name}


@app.delete("/projects/{project_id}")
def delete_project(project_id: str) -> dict:
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, project["revision"])
        jobs = db.execute("SELECT id FROM jobs WHERE project_id = ?", (project_id,)).fetchall()
        db.execute("DELETE FROM jobs WHERE project_id = ?", (project_id,))
        db.execute("DELETE FROM segments WHERE project_id = ?", (project_id,))
        db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    # Commit before removing files so a failed database transaction leaves the project usable.
    directories = [project_directory(project_id), *(job_directory(job["id"]) for job in jobs)]
    for directory in directories:
        try:
            shutil.rmtree(directory)
        except FileNotFoundError:
            pass
        except OSError:
            log.exception("Could not clean up deleted project files at %s", directory)
    return {"id": project_id}


@app.post("/projects/{project_id}/transcribe", status_code=202)
def start_transcription(project_id: str, data: Revision) -> dict:
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, data.revision)
        voice_for(project["language"], project["voice"])
        if db.execute("SELECT 1 FROM segments WHERE project_id = ?", (project_id,)).fetchone():
            raise HTTPException(409, "This project already has a transcript.")
        return {"job_id": enqueue(db, project, "prepare")}


@app.post("/projects/{project_id}/translate", status_code=202)
def change_language(project_id: str, data: LanguageChange) -> dict:
    voice = voice_for(data.language, data.voice)
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, data.revision)
        if data.language == project["language"]:
            raise HTTPException(422, "Choose a different language or retry the translation job.")
        db.execute(
            "UPDATE projects SET language = ?, voice = ?, revision = revision + 1 WHERE id = ?",
            (data.language, voice, project_id),
        )
        db.execute("DELETE FROM segments WHERE project_id = ?", (project_id,))
        return {"job_id": enqueue(db, project_row(db, project_id), "prepare")}


@app.patch("/projects/{project_id}/voice")
def change_voice(project_id: str, data: VoiceChange) -> dict:
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, data.revision)
        voice_for(project["language"], data.voice)
        if data.voice != project["voice"]:
            db.execute(
                "UPDATE projects SET voice = ?, revision = revision + 1 WHERE id = ?",
                (data.voice, project_id),
            )
        return {"revision": project_row(db, project_id)["revision"]}


def save_edits(db: sqlite3.Connection, project: sqlite3.Row, edits: list[IdentifiedEdit]) -> int:
    changed = False
    for edit in edits:
        row = db.execute(
            "SELECT translated_text FROM segments WHERE id = ? AND project_id = ?",
            (edit.id, project["id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Segment not found in this project.")
        if edit.translated_text != row["translated_text"]:
            db.execute(
                "UPDATE segments SET translated_text = ? WHERE id = ?", (edit.translated_text, edit.id)
            )
            changed = True
    if changed:
        db.execute("UPDATE projects SET revision = revision + 1 WHERE id = ?", (project["id"],))
    return project["revision"] + int(changed)


@app.patch("/segments/{segment_id}")
def change_segment(segment_id: str, data: SegmentChange) -> dict:
    with database(write=True) as db:
        row = db.execute("SELECT project_id FROM segments WHERE id = ?", (segment_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Segment not found.")
        project = project_row(db, row["project_id"])
        assert_editable(db, project, data.revision)
        edit = IdentifiedEdit(id=segment_id, translated_text=data.translated_text)
        return {"revision": save_edits(db, project, [edit])}


@app.patch("/projects/{project_id}/segments")
def change_segments(project_id: str, data: TranscriptChange) -> dict:
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, data.revision)
        return {"revision": save_edits(db, project, data.segments)}


@app.post("/projects/{project_id}/generate", status_code=202)
def generate(project_id: str, data: Generate) -> dict:
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, data.revision)
        voice_for(project["language"], project["voice"])
        if not db.execute("SELECT 1 FROM segments WHERE project_id = ?", (project_id,)).fetchone():
            raise HTTPException(409, "Prepare the translated transcript before generating a dub.")
        if data.segment_id is not None and not db.execute(
            "SELECT 1 FROM segments WHERE project_id = ? AND id = ?", (project_id, data.segment_id)
        ).fetchone():
            raise HTTPException(404, "The selected segment is not part of this transcript.")
        return {"job_id": enqueue(db, project, "dub", regenerate_segment_id=data.segment_id)}


@app.post("/projects/{project_id}/segments/{segment_id}/check-timing", status_code=202)
def check_timing(project_id: str, segment_id: str, data: TimingCheck) -> dict:
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, data.revision)
        voice_for(project["language"], project["voice"])
        if not db.execute(
            "SELECT 1 FROM segments WHERE project_id = ? AND id = ?", (project_id, segment_id)
        ).fetchone():
            raise HTTPException(404, "The selected segment is not part of this transcript.")
        return {"job_id": enqueue(
            db, project, "timing", timing_segment_id=segment_id, timing_text=data.translated_text
        )}


@app.post("/projects/{project_id}/lipsync", status_code=202)
def lipsync(project_id: str, data: LipSync) -> dict:
    if data.provider == "local" and not local_available():
        raise HTTPException(409, "Configure Wav2Lip on the API and worker to enable local lip-sync.")
    if data.provider == "sync" and not (data.consent and os.environ.get("SYNC_API_KEY")):
        raise HTTPException(409, "Sync needs a server API key and consent to send this project's media.")
    with database(write=True) as db:
        project = project_row(db, project_id)
        assert_editable(db, project, data.revision)
        dub = db.execute(
            """SELECT id FROM jobs WHERE project_id = ? AND revision = ?
               AND status = 'completed' AND kind = 'dub' ORDER BY rowid DESC LIMIT 1""",
            (project_id, data.revision),
        ).fetchone()
        if dub is None:
            raise HTTPException(409, "Generate a dub for the current revision before using lip-sync.")
        return {"job_id": enqueue(db, project, data.provider, dub["id"])}


@app.get("/jobs/{job_id}")
def job_detail(job_id: str) -> dict:
    with database() as db:
        return dict(job_row(db, job_id))


@app.post("/jobs/{job_id}/retry", status_code=202)
def retry(job_id: str) -> dict:
    with database(write=True) as db:
        job = job_row(db, job_id)
        if job["status"] != "failed":
            raise HTTPException(409, "Only failed jobs can be retried.")
        project = project_row(db, job["project_id"])
        assert_editable(db, project, job["revision"])
        if job["kind"] in {"prepare", "dub", "timing"}:
            voice_for(job["language"], job["voice"])
        if job["timing_segment_number"] is not None:
            raise HTTPException(409, "Shorten the flagged translation and regenerate the segment.")
        if job["kind"] == "sync" and (
            job["provider_terminal"] or (job["submission_started"] and not job["provider_job_id"])
        ):
            raise HTTPException(409, "Check the Sync dashboard before explicitly starting another lip-sync.")
        # Keep a known provider ID so retry resumes polling without uploading or spending quota again.
        db.execute(
            """UPDATE jobs SET status = 'queued', stage = 'queued', progress = 0,
               error = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
            (job_id,),
        )
        return {"job_id": job_id}


@app.get("/projects/{project_id}/source")
def source_media(project_id: str) -> FileResponse:
    with database() as db:
        project_row(db, project_id)
    directory = project_directory(project_id)
    preview = directory / "preview.mp4"
    return FileResponse(preview if preview.is_file() else directory / "source.mp4", media_type="video/mp4")


@app.get("/projects/{project_id}/export")
def export_media(
    project_id: str,
    format: Literal["mp4", "srt"] = Query("mp4"),
    job_id: str | None = None,
    download: bool = True,
) -> FileResponse:
    with database() as db:
        project = project_row(db, project_id)
        if job_id is None:
            artifacts = latest_artifacts(db, project)
            job_id = next((artifact["id"] for artifact in artifacts if not artifact["stale"]), None)
            if job_id is None:
                raise HTTPException(404, "Generate an output for the current transcript first.")
        job = job_row(db, job_id)
        if job["project_id"] != project_id or job["status"] != "completed" or job["kind"] in {"prepare", "timing"}:
            raise HTTPException(404, "Output not found.")
        if format == "srt" or job["kind"] == "mock":
            directory = job_directory(job["dub_id"] or job_id)
            path = directory / f"dubbed.{format}"
        elif job["kind"] in {"sync", "local"}:
            path = job_directory(job_id) / "synced.mp4"
        else:
            path = job_directory(job_id) / "dubbed.mp4"
    if not path.is_file():
        raise HTTPException(404, "The output file is missing. Generate a new output.")
    media_type = "video/mp4" if format == "mp4" else "application/x-subrip"
    return FileResponse(
        path, media_type=media_type,
        filename=f"{Path(project['name']).stem}-{job['language']}-{job['kind']}.{format}" if download else None,
    )
