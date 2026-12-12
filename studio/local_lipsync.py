import os
import sqlite3
import subprocess
import tempfile
from pathlib import Path

from studio.media import inspect_source, media_command
from studio.models import StudioError
from studio.store import job_directory, project_directory, report


def local_configuration() -> tuple[Path, Path, Path]:
    cache = Path(__file__).resolve().parent.parent / ".cache"
    defaults = {
        "WAV2LIP_DIR": cache / "Wav2Lip",
        "WAV2LIP_PYTHON": cache / "wav2lip-venv/bin/python",
        "WAV2LIP_CHECKPOINT": cache / "wav2lip.pth",
    }
    checkout, python, checkpoint = [
        Path(os.environ.get(name, default)).expanduser().absolute()
        for name, default in defaults.items()
    ]
    upstream = checkout / "inference.py"
    detector = checkout / "face_detection/detection/sfd/s3fd.pth"
    if not (upstream.is_file() and checkpoint.is_file() and detector.is_file()):
        raise StudioError("Wav2Lip needs its inference.py, a model checkpoint, and the s3fd.pth face detector.")
    if not python.is_file() or not os.access(python, os.X_OK):
        raise StudioError("WAV2LIP_PYTHON must point to the executable in the Wav2Lip environment.")
    return upstream, python, checkpoint


def local_available() -> bool:
    try:
        local_configuration()
        return True
    except StudioError:
        return False


def run_local(job: sqlite3.Row, duration_ms: int) -> None:
    target = job_directory(job["id"]) / "synced.mp4"
    if target.is_file():
        return
    upstream, python, checkpoint = local_configuration()
    runtime = Path(__file__).with_name("wav2lip_runtime.py")
    source = project_directory(job["project_id"]) / "source.mp4"
    audio = job_directory(job["dub_id"]) / "dub.wav"
    if not audio.is_file():
        raise StudioError("The aligned dub is missing. Generate it again before running local lip-sync.")

    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".wav2lip-", dir=target.parent) as folder:
        temporary = Path(folder)
        (temporary / "temp").mkdir()
        _, stream = inspect_source(source)
        report(job["id"], "wav2lip_preparing", 10)
        media_command(
            "ffmpeg", "-v", "error", "-i", str(source), "-map", f"0:{stream}", "-an",
            "-vf", "fps=25,scale='min(960,iw)':'min(540,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(temporary / "face.mp4"),
        )
        # The model needs roughly 200 ms of mel context to render the final video frames.
        media_command(
            "ffmpeg", "-v", "error", "-i", str(audio), "-af", "apad=pad_dur=0.22",
            "-ar", "16000", "-c:a", "pcm_s16le", str(temporary / "audio.wav"),
        )
        environment = os.environ.copy()
        environment.pop("SYNC_API_KEY", None)
        environment["TORCH_FORCE_WEIGHTS_ONLY_LOAD"] = "1"
        report(job["id"], "wav2lip_inference", 30)
        try:
            result = subprocess.run(
                [str(python), str(runtime), str(upstream), "--checkpoint_path", str(checkpoint),
                 "--face", "face.mp4", "--audio", "audio.wav", "--outfile", "inference.mp4",
                 "--face_det_batch_size", "4", "--wav2lip_batch_size", "8"],
                cwd=temporary, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                errors="replace", timeout=900, check=False,
                env=environment,
            )
        except subprocess.TimeoutExpired as error:
            raise StudioError("Wav2Lip timed out. Try a shorter clip with a clearly visible face.") from error

        frames = temporary / "temp/result.avi"
        if result.returncode or not frames.is_file():
            if "Face not detected" in result.stderr:
                raise StudioError("Wav2Lip could not detect a face in every frame. Try a well-lit, front-facing clip.")
            message = result.stderr.strip().splitlines()
            detail = message[-1][:300] if message else "No output video was produced."
            raise StudioError(f"Wav2Lip failed. Check the local installation and checkpoints. {detail}")

        report(job["id"], "wav2lip_finalizing", 90)
        output = temporary / "synced.mp4"
        media_command(
            "ffmpeg", "-v", "error", "-i", str(frames), "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0", "-vf", "tpad=stop_mode=clone:stop_duration=0.12",
            "-t", f"{duration_ms / 1000:.3f}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart", str(output),
        )
        actual_ms, _ = inspect_source(output)
        if actual_ms < duration_ms - 40:
            raise StudioError("Wav2Lip returned too few frames. The original dubbed export is still available.")
        output.replace(target)
