import hashlib
import json
import re
import sys
import tempfile
import wave
from collections.abc import Callable
from importlib.metadata import version
from itertools import islice
from pathlib import Path

from studio.media import (
    SAMPLES_PER_MS,
    SPEECH_RATE,
    SegmentTimingError,
    extract_speech,
    fit_speech,
    inspect_source,
    mux_video,
    srt_timestamp,
)
from studio.models import KOKORO_MODEL, LANGUAGES, WHISPER_MODEL, Segment, SourceSegment, StudioError, Transcript


def localize(source: Path, language: str) -> Transcript:
    print("Extracting source audio", file=sys.stderr)
    duration_ms, _ = inspect_source(source)
    with tempfile.TemporaryDirectory(prefix="studio-transcribe-") as directory:
        wav_path = Path(directory) / "source.wav"
        extract_speech(source, wav_path, duration_ms)
        timings = transcribe(wav_path, duration_ms)
    return translate(timings, language, source, duration_ms)


def transcribe(wav_path: Path, duration_ms: int) -> list[SourceSegment]:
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
            timings.append(SourceSegment(start_ms=start_ms, end_ms=end_ms, source_text=text))
            previous_end = end_ms
    if not timings:
        raise StudioError("No speech was detected. Try a clip with clear English dialogue.")
    return timings


def translation_sentences(text: str) -> list[str]:
    # These spoken fillers can turn into literal, ungrammatical phrases in MarianMT.
    cleaned = re.sub(r"\bjust (?:kind|sort) of\s+|\bjust (?=couldn['’]t\b)", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bmake the adaptation from\b", "adapt from", cleaned, flags=re.IGNORECASE)
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])", cleaned.strip() or text)


def translate(
    timings: list[SourceSegment], language: str, source: Path, duration_ms: int, *,
    voice: str | None = None, cache_dir: Path | None = None,
) -> Transcript:
    print(f"Translating {len(timings)} segment(s) with MarianMT", file=sys.stderr)
    target = LANGUAGES.get(language)
    if target is None:
        raise StudioError("Choose a supported target language.")
    try:
        import torch
        from transformers import MarianMTModel, MarianTokenizer

        tokenizer = MarianTokenizer.from_pretrained(target.translation_model)
        model = MarianMTModel.from_pretrained(target.translation_model).eval()

        def decode(sentences: list[str], **generation: int | float) -> list[str]:
            inputs = tokenizer(sentences, padding=True, return_tensors="pt")
            with torch.inference_mode():
                translated = model.generate(**inputs, max_new_tokens=160, **generation)
            return tokenizer.batch_decode(translated, skip_special_tokens=True)

        sentences = [translation_sentences(segment.source_text) for segment in timings]
        decoded = iter(decode([sentence for segment in sentences for sentence in segment]))
        translations = [" ".join(islice(decoded, len(segment))) for segment in sentences]
    except Exception as error:
        raise StudioError(f"MarianMT translation failed: {error}") from error

    transcript = Transcript(
        source_video=source, duration_ms=duration_ms, language=language,
        segments=[
            Segment(**segment.model_dump(), translated_text=text)
            for segment, text in zip(timings, translations, strict=True)
        ],
    )

    def alternatives(index: int) -> list[str]:
        count = 4
        try:
            decoded = decode(sentences[index], num_beams=6, num_return_sequences=count, length_penalty=0.2)
        except Exception as error:
            raise StudioError(f"MarianMT could not generate shorter alternatives: {error}") from error
        return [
            " ".join(parts)
            for parts in zip(*(decoded[offset::count] for offset in range(count)))
            if all(part.strip() for part in parts)
        ]

    try:
        fit_translations(transcript, voice or target.voices[0], cache_dir, alternatives)
    except (StudioError, OSError) as error:
        # The translated transcript is still useful if local synthesis is unavailable.
        print(f"Could not check initial translation timing: {error}", file=sys.stderr)
    return transcript


def speech_synthesizer(
    language_code: str,
    voice: str,
    raw_path: Path,
    cache_dir: Path | None,
    on_synthesis: Callable[[int], None] | None = None,
) -> Callable[[str, int, bool], Path]:
    tts = None
    cache_version = version("kokoro") if cache_dir is not None else None
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)

    def speech(text: str, number: int, regenerate: bool = False) -> Path:
        nonlocal tts
        speech_path = raw_path
        if cache_dir is not None:
            settings = (KOKORO_MODEL, cache_version, language_code, voice, SPEECH_RATE, text)
            key = hashlib.sha256(json.dumps(settings).encode()).hexdigest()
            speech_path = cache_dir / f"{key}.wav"
            if speech_path.is_file() and not regenerate:
                print(f"Reusing speech for segment {number}", file=sys.stderr)
                return speech_path
        if on_synthesis:
            on_synthesis(number)
        if tts is None:
            tts = kokoro_pipeline(language_code, voice)
        synthesize_segment(tts, voice, text, number, raw_path)
        if speech_path != raw_path:
            raw_path.replace(speech_path)
        return speech_path

    return speech


def neighbor_bounds(transcript: Transcript, index: int) -> tuple[int, int]:
    segments = transcript.segments
    start = segments[index - 1].end_ms if index else 0
    end = segments[index + 1].start_ms if index + 1 < len(segments) else transcript.duration_ms
    return start, end


def fit_segment(source: Path, target: Path, segment: Segment) -> tuple[Path, int, int]:
    with wave.open(str(source), "rb") as audio:
        frames = audio.getnframes()
    target.unlink(missing_ok=True)
    fitted = fit_speech(source, target, frames, (segment.end_ms - segment.start_ms) * SAMPLES_PER_MS)
    with wave.open(str(fitted), "rb") as audio:
        fitted_frames = audio.getnframes()
    return fitted, frames, (fitted_frames + SAMPLES_PER_MS - 1) // SAMPLES_PER_MS


def segment_placement(transcript: Transcript, index: int, speech_ms: int, previous_end: int) -> tuple[int, int]:
    segment = transcript.segments[index]
    previous_source_end, next_start = neighbor_bounds(transcript, index)
    # Reserve neighboring source speech and any silence already needed by an earlier line.
    available_start = max(previous_end, previous_source_end)
    start = segment.start_ms
    if speech_ms > segment.end_ms - segment.start_ms:
        start = max(available_start, segment.end_ms - speech_ms)
    return start, next_start - available_start


def fit_translations(
    transcript: Transcript, voice: str, cache_dir: Path | None, alternatives: Callable[[int], list[str]],
) -> None:
    language_code = LANGUAGES[transcript.language].speech_code
    previous_end = 0
    with tempfile.TemporaryDirectory(
        prefix=".studio-fit-translation-", dir=cache_dir.parent if cache_dir is not None else None,
    ) as directory:
        temporary = Path(directory)
        speech = speech_synthesizer(language_code, voice, temporary / "raw.wav", cache_dir)
        fitted_path = temporary / "fitted.wav"
        for index, segment in enumerate(transcript.segments):
            text = segment.translated_text
            _, _, speech_ms = fit_segment(speech(text, index + 1), fitted_path, segment)
            start, available_ms = segment_placement(transcript, index, speech_ms, previous_end)
            if speech_ms <= available_ms:
                previous_end = start + speech_ms
                continue
            for candidate in dict.fromkeys(alternatives(index)):
                if candidate == text:
                    continue
                _, _, candidate_ms = fit_segment(speech(candidate, index + 1), fitted_path, segment)
                if candidate_ms <= available_ms:
                    start, _ = segment_placement(transcript, index, candidate_ms, previous_end)
                    segment.translated_text = candidate
                    previous_end = start + candidate_ms
                    break
            else:
                previous_end = segment.end_ms


def check_segment_timing(
    transcript: Transcript, voice: str, index: int, text: str, cache_dir: Path
) -> tuple[int, int, int]:
    language_code = LANGUAGES[transcript.language].speech_code
    previous_end = 0
    with tempfile.TemporaryDirectory(prefix=".studio-timing-", dir=cache_dir.parent) as directory:
        temporary = Path(directory)
        speech = speech_synthesizer(language_code, voice, temporary / "raw.wav", cache_dir)
        fitted_path = temporary / "fitted.wav"
        for position, segment in enumerate(transcript.segments[:index + 1]):
            source = speech(text if position == index else segment.translated_text, position + 1)
            _, frames, speech_ms = fit_segment(source, fitted_path, segment)
            start, available_ms = segment_placement(transcript, position, speech_ms, previous_end)
            if position == index:
                return (frames + SAMPLES_PER_MS - 1) // SAMPLES_PER_MS, available_ms, speech_ms
            if speech_ms > available_ms:
                raise SegmentTimingError(position + 1, frames, speech_ms, available_ms)
            previous_end = start + speech_ms
    raise StudioError("The selected line is no longer in the transcript.")


def render(
    transcript: Transcript,
    output: Path,
    voice: str | None = None,
    *,
    report: Callable[[str, int], None] | None = None,
    keep_audio: bool = False,
    cache_dir: Path | None = None,
    regenerate_segment: int | None = None,
) -> None:
    import numpy as np

    language = LANGUAGES[transcript.language]
    language_code, voices = language.speech_code, language.voices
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

    def report_synthesis(number: int) -> None:
        if report:
            report("synthesizing", 5 + (number - 1) * 80 // len(transcript.segments))

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".studio-render-", dir=output.parent) as directory:
        temporary = Path(directory)
        exports = temporary / "exports"
        exports.mkdir()
        timeline = np.zeros(duration_ms * SAMPLES_PER_MS, dtype="<i2")
        aligned = []
        previous_end = 0
        speech = speech_synthesizer(language_code, voice, temporary / "raw.wav", cache_dir, report_synthesis)
        fitted_path = temporary / "fitted.wav"
        for number, segment in enumerate(transcript.segments, start=1):
            progress = (number - 1) * 80 // len(transcript.segments)
            speech_path = speech(segment.translated_text, number, number == regenerate_segment)

            if report:
                report("aligning", 5 + progress + 40 // len(transcript.segments))
            fitted, frames, speech_ms = fit_segment(speech_path, fitted_path, segment)
            start_ms, available_ms = segment_placement(transcript, number - 1, speech_ms, previous_end)
            if speech_ms > available_ms:
                raise SegmentTimingError(number, frames, speech_ms, available_ms)
            with wave.open(str(fitted), "rb") as audio:
                sample_count = audio.getnframes()
                samples = np.frombuffer(audio.readframes(sample_count), dtype="<i2")
            aligned.append((start_ms, speech_ms, samples))
            previous_end = start_ms + speech_ms

        # Place each line as close to its original start as possible while protecting later lines.
        cues = []
        next_start = duration_ms
        for index in reversed(range(len(aligned))):
            earliest_start, speech_ms, samples = aligned[index]
            segment = transcript.segments[index]
            next_source_start = transcript.segments[index + 1].start_ms if index + 1 < len(aligned) else duration_ms
            start_ms = max(earliest_start, min(segment.start_ms, min(next_start, next_source_start) - speech_ms))
            next_start = start_ms
            start = start_ms * SAMPLES_PER_MS
            timeline[start:start + len(samples)] = samples
            cues.append(
                f"{index + 1}\n{srt_timestamp(start_ms)} --> {srt_timestamp(start_ms + speech_ms)}"
                f"\n{segment.translated_text}\n"
            )

        print("Exporting dubbed MP4 and SRT", file=sys.stderr)
        if report:
            report("dubbing", 90)
        dub_path = temporary / "dub.wav"
        write_wav(dub_path, timeline.tobytes())
        mux_video(source, stream, dub_path, exports / "dubbed.mp4")
        (exports / "dubbed.srt").write_text("\n".join(reversed(cues)), encoding="utf-8")
        if keep_audio:
            dub_path.replace(exports / "dub.wav")
        exports.rename(output)


def kokoro_pipeline(language_code: str, voice: str):
    print(f"Loading Kokoro voice {voice}", file=sys.stderr)
    try:
        from kokoro import KPipeline

        return KPipeline(lang_code=language_code, repo_id=KOKORO_MODEL, device="cpu")
    except Exception as error:
        raise StudioError(f"Could not initialize Kokoro: {error}") from error


def synthesize_segment(tts, voice: str, text: str, number: int, output: Path) -> None:
    import numpy as np

    print(f"Synthesizing segment {number}", file=sys.stderr)
    try:
        chunks = [
            audio.detach().cpu().numpy()
            for _, _, audio in tts(text, voice=voice)
            if audio is not None and audio.numel()
        ]
    except Exception as error:
        raise StudioError(f"Kokoro could not synthesize segment {number}: {error}") from error
    if not chunks:
        raise StudioError(f"Kokoro produced no speech for segment {number}. Edit its translated_text.")
    pcm = (np.clip(np.concatenate(chunks), -1, 1) * 32_767).astype("<i2")
    write_wav(output, pcm.tobytes())


def write_wav(path: Path, frames: bytes) -> None:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SPEECH_RATE)
        audio.writeframes(frames)
