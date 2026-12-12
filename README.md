# AI Video Localization Studio

Phase 1 dubs a single-speaker English MP4 of up to 15 seconds into Hindi or Spanish on Apple Silicon. MLX Whisper transcribes the audio, MarianMT translates it, and Kokoro speaks the reviewed translation. FFmpeg preserves the video and replaces the original soundtrack.

## Setup

```sh
brew install python@3.12 ffmpeg espeak-ng
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The first run downloads the model weights from Hugging Face. Media processing takes place locally. To place the model cache inside the project, run `export HF_HOME="$PWD/.cache/huggingface"` before running the CLI.

## Dub a video

Use a short English talking-head MP4 with clear speech. Prepare a transcript, then edit each segment's `translated_text` in the JSON before rendering.

```sh
python -m studio prepare sample.mp4 --language hi --transcript artifacts/hindi.json
python -m studio render artifacts/hindi.json --output artifacts/hindi
```

For Spanish, use `--language es` and new transcript and output paths. The default voices are `hf_alpha` (Hindi) and `ef_dora` (Spanish). Use `--voice` on `render` to select another Kokoro voice for that language.

The output directory contains `dubbed.mp4` and UTF-8 `dubbed.srt`. The CLI pads gaps with silence and speeds up speech by up to 20% when needed. If a line still exceeds its slot, shorten the flagged translation and rerun `render`. Use a new output directory to keep a previous export.

## FastAPI

```sh
python -m uvicorn studio.api:app
curl http://127.0.0.1:8000/health
```

Phase 1 exposes a health endpoint. Transcription, translation, and dubbing run through the CLI.
