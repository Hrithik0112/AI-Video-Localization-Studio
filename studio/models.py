from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_VIDEO_MS = 15_000
WHISPER_MODEL = "mlx-community/whisper-base.en-mlx"
KOKORO_MODEL = "hexgrad/Kokoro-82M"


@dataclass(frozen=True)
class TargetLanguage:
    name: str
    translation_model: str
    speech_code: str
    voices: tuple[str, ...]


LANGUAGES = {
    "hi": TargetLanguage("Hindi", "Helsinki-NLP/opus-mt-en-hi", "h", ("hf_alpha", "hf_beta", "hm_omega", "hm_psi")),
    "es": TargetLanguage("Spanish", "Helsinki-NLP/opus-mt-en-es", "e", ("ef_dora", "em_alex", "em_santa")),
}


class StudioError(Exception):
    pass


class SourceSegment(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0, le=MAX_VIDEO_MS)
    source_text: str

    @field_validator("source_text")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        text = " ".join(value.split())
        if not text:
            raise ValueError("Text cannot be empty.")
        return text


class Segment(SourceSegment):
    translated_text: str

    @field_validator("translated_text")
    @classmethod
    def normalize_translation(cls, value: str) -> str:
        return cls.normalize_text(value)


class Transcript(BaseModel):
    source_video: Path
    duration_ms: int = Field(gt=0, le=MAX_VIDEO_MS)
    language: str
    segments: list[Segment] = Field(min_length=1)

    @model_validator(mode="after")
    def check_timeline(self) -> "Transcript":
        if self.language not in LANGUAGES:
            raise ValueError("Choose a supported target language.")
        previous_end = 0
        for number, segment in enumerate(self.segments, start=1):
            if not previous_end <= segment.start_ms < segment.end_ms <= self.duration_ms:
                raise ValueError(f"Segment {number} overlaps another segment or falls outside the video.")
            previous_end = segment.end_ms
        return self
