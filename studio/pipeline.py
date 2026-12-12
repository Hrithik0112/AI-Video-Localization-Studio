import re
import sys
import tempfile
import wave
from itertools import islice
from pathlib import Path

from studio.media import (
    SAMPLES_PER_MS,
    SPEECH_RATE,
    extract_speech,
    fit_speech,
    inspect_source,
    mux_video,
    srt_timestamp,
)
from studio.models import KOKORO_MODEL, LANGUAGES, WHISPER_MODEL, Segment, StudioError, Transcript


def localize(source: Path, language: str) -> Transcript:
    print("Extracting source audio", file=sys.stderr)
    duration_ms, _ = inspect_source(source)
    with tempfile.TemporaryDirectory(prefix="studio-transcribe-") as directory:
        wav_path = Path(directory) / "source.wav"
        extract_speech(source, wav_path, duration_ms)
        print("Transcribing English speech with MLX Whisper", file=sys.stderr)
        try:
            import mlx_whisper

            result = mlx_whisper.transcribe(
                str(wav_path), path_or_hf_repo=WHISPER_MODEL, language="en", verbose=None
            )
        except Exception as error:
            raise StudioError(f"MLX Whisper transcription failed: {error}") from error

    timings = []
    previous_end = 0
    for item in result["segments"]:
        text = item["text"].strip()
        start_ms = max(previous_end, round(item["start"] * 1_000))
        end_ms = min(duration_ms, round(item["end"] * 1_000))
        if text and start_ms < end_ms:
            timings.append((start_ms, end_ms, text))
            previous_end = end_ms
    if not timings:
        raise StudioError("No speech was detected. Try a clip with clear English dialogue.")

    print(f"Translating {len(timings)} segment(s) with MarianMT", file=sys.stderr)
    try:
        import torch
        from transformers import MarianMTModel, MarianTokenizer

        model_name, _, _ = LANGUAGES[language]
        tokenizer = MarianTokenizer.from_pretrained(model_name)
        model = MarianMTModel.from_pretrained(model_name).eval()
        # Whisper can put several sentences in one segment. MarianMT works on sentences.
        sentences = [re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) for _, _, text in timings]
        inputs = tokenizer(
            [sentence for segment in sentences for sentence in segment],
            padding=True,
            return_tensors="pt",
        )
        with torch.inference_mode():
            translated = model.generate(**inputs, max_new_tokens=160)
        decoded = iter(tokenizer.batch_decode(translated, skip_special_tokens=True))
        translations = [" ".join(islice(decoded, len(segment))) for segment in sentences]
    except Exception as error:
        raise StudioError(f"MarianMT translation failed: {error}") from error

    return Transcript(
        source_video=source,
        duration_ms=duration_ms,
        language=language,
        segments=[
            Segment(start_ms=start, end_ms=end, source_text=text, translated_text=translation)
            for (start, end, text), translation in zip(timings, translations, strict=True)
        ],
    )


def render(transcript: Transcript, output: Path, voice: str | None = None) -> None:
    import numpy as np

    _, language_code, voices = LANGUAGES[transcript.language]
    if voice is None:
        voice = voices[0]
    if voice not in voices:
        raise StudioError(f"Select a voice for {transcript.language}: {', '.join(voices)}.")
    if output.exists():
        raise StudioError(f"Output directory already exists. Choose a new path: {output}")
    source = transcript.source_video.resolve()
    duration_ms, stream = inspect_source(source)
    if duration_ms != transcript.duration_ms:
        raise StudioError("The source video's duration changed. Prepare a new transcript.")

    print(f"Loading Kokoro voice {voice}", file=sys.stderr)
    try:
        from kokoro import KPipeline

        tts = KPipeline(lang_code=language_code, repo_id=KOKORO_MODEL, device="cpu")
    except Exception as error:
        raise StudioError(f"Could not initialize Kokoro: {error}") from error

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".studio-render-", dir=output.parent) as directory:
        temporary = Path(directory)
        exports = temporary / "exports"
        exports.mkdir()
        timeline = np.zeros(duration_ms * SAMPLES_PER_MS, dtype="<i2")
        cues = []
        raw_path = temporary / "raw.wav"
        fitted_path = temporary / "fitted.wav"
        for number, segment in enumerate(transcript.segments, start=1):
            print(f"Synthesizing and aligning segment {number}", file=sys.stderr)
            try:
                chunks = [
                    audio.detach().cpu().numpy()
                    for _, _, audio in tts(segment.translated_text, voice=voice)
                    if audio is not None and audio.numel()
                ]
            except Exception as error:
                raise StudioError(f"Kokoro could not synthesize segment {number}: {error}") from error
            if not chunks:
                raise StudioError(f"Kokoro produced no speech for segment {number}. Edit its translated_text.")
            speech = np.concatenate(chunks)
            pcm = (np.clip(speech, -1, 1) * 32_767).astype("<i2")
            write_wav(raw_path, pcm.tobytes())
            start = segment.start_ms * SAMPLES_PER_MS
            window = (segment.end_ms - segment.start_ms) * SAMPLES_PER_MS
            fitted_path.unlink(missing_ok=True)
            fitted = fit_speech(raw_path, fitted_path, len(pcm), window, number)
            with wave.open(str(fitted), "rb") as audio:
                sample_count = audio.getnframes()
                timeline[start:start + sample_count] = np.frombuffer(audio.readframes(sample_count), dtype="<i2")
            end_ms = segment.start_ms + (sample_count + SAMPLES_PER_MS - 1) // SAMPLES_PER_MS
            cues.append(
                f"{number}\n{srt_timestamp(segment.start_ms)} --> {srt_timestamp(end_ms)}"
                f"\n{segment.translated_text}\n"
            )

        print("Exporting dubbed MP4 and SRT", file=sys.stderr)
        dub_path = temporary / "dub.wav"
        write_wav(dub_path, timeline.tobytes())
        mux_video(source, stream, dub_path, exports / "dubbed.mp4")
        (exports / "dubbed.srt").write_text("\n".join(cues), encoding="utf-8")
        exports.rename(output)


def write_wav(path: Path, frames: bytes) -> None:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SPEECH_RATE)
        audio.writeframes(frames)
