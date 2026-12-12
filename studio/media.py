import json
import shutil
import subprocess
import wave
from decimal import Decimal
from pathlib import Path

from studio.models import MAX_VIDEO_MS, StudioError

SPEECH_RATE = 24_000
SAMPLES_PER_MS = SPEECH_RATE // 1_000
MAX_TEMPO = 1.2


class SegmentTimingError(StudioError):
    def __init__(self, number: int, samples: int, fitted_ms: int, window_ms: int) -> None:
        self.number = number
        self.spoken_ms = (samples + SAMPLES_PER_MS - 1) // SAMPLES_PER_MS
        self.fitted_ms = fitted_ms
        self.window_ms = window_ms
        super().__init__(
            f"Segment {number} needs {(fitted_ms - window_ms) / 1_000:.3f}s less speech "
            f"at {MAX_TEMPO:.2f}× speed. Shorten its translation and regenerate."
        )


def media_command(program: str, *args: str) -> bytes:
    if shutil.which(program) is None:
        raise StudioError(f"{program} is required. Install FFmpeg and check your PATH.")
    result = subprocess.run(
        [program, *args], stdin=subprocess.DEVNULL, capture_output=True, check=False
    )
    if result.returncode:
        error = result.stderr.decode(errors="replace").strip()
        raise StudioError(f"{program} failed: {error or f'exit status {result.returncode}'}")
    return result.stdout


def inspect_source(source: Path) -> tuple[int, int]:
    if not source.is_file() or source.suffix.lower() != ".mp4":
        raise StudioError("Choose an existing MP4 video.")
    info = json.loads(
        media_command(
            "ffprobe", "-v", "error", "-show_entries",
            "format=format_name,duration:format_tags=major_brand:"
            "stream=index,codec_type,duration:stream_disposition=attached_pic",
            "-of", "json", str(source),
        )
    )
    container = info["format"]
    brand = container.get("tags", {}).get("major_brand", "").strip()
    if "mp4" not in container["format_name"].split(",") or brand == "qt":
        raise StudioError("The file is not an MP4 container.")
    streams = info["streams"]
    video = next(
        (
            stream for stream in streams
            if stream["codec_type"] == "video" and not stream.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    if video is None or all(stream["codec_type"] != "audio" for stream in streams):
        raise StudioError("The input must contain a video stream and an audio track.")
    container_ms = Decimal(container.get("duration", "0")) * 1_000
    video_ms = Decimal(video.get("duration", str(container_ms / 1_000))) * 1_000
    if max(container_ms, video_ms) > MAX_VIDEO_MS or video_ms < 1:
        raise StudioError("The MP4 must be at most 15 seconds and have a measurable duration.")
    return int(video_ms), video["index"]


def extract_speech(source: Path, target: Path, duration_ms: int) -> None:
    media_command(
        "ffmpeg", "-v", "error", "-i", str(source), "-map", "0:a:0",
        "-af", "aformat=channel_layouts=mono,loudnorm=I=-23:LRA=7:TP=-2",
        "-t", f"{duration_ms / 1_000:.3f}", "-ar", "16000", "-c:a", "pcm_s16le", str(target),
    )


def fit_speech(source: Path, target: Path, samples: int, window: int) -> Path:
    if samples <= window:
        return source
    # Try the original slot first. Use the measured maximum-speed audio if it still runs long.
    tempo = min(MAX_TEMPO, samples / window * 1.02)
    while True:
        media_command(
            "ffmpeg", "-v", "error", "-i", str(source), "-af", f"atempo={tempo:.6f}",
            "-c:a", "pcm_s16le", str(target),
        )
        with wave.open(str(target), "rb") as wav:
            frames = wav.getnframes()
            if frames == 0:
                # Very short inputs can be dropped by atempo. Keep the original waveform.
                return source
            if frames <= window or tempo == MAX_TEMPO:
                return target
        target.unlink()
        tempo = MAX_TEMPO


def mux_video(source: Path, stream: int, dubbing: Path, target: Path) -> None:
    media_command(
        "ffmpeg", "-v", "error", "-i", str(source), "-i", str(dubbing), "-map", f"0:{stream}",
        "-map", "1:a:0", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264",
        "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-b:a", "96k", "-movflags", "+faststart", str(target),
    )


def srt_timestamp(milliseconds: int) -> str:
    seconds, milliseconds = divmod(milliseconds, 1_000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}"
