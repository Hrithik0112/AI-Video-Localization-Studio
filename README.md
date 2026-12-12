# AI Video Localization Studio

Localize a single-speaker English MP4 of up to 15 seconds into Hindi or Spanish on Apple Silicon. MLX Whisper transcribes the audio, MarianMT translates it, and Kokoro speaks the reviewed translation. FFmpeg preserves the visual content and replaces the original soundtrack.

## Setup

```sh
brew install python@3.12 ffmpeg espeak-ng
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The first run downloads the model weights from Hugging Face. Media processing takes place locally. To place the model cache inside the project, run `export HF_HOME="$PWD/.cache/huggingface"` before running the CLI.

## Run the studio

Install Node.js 22 and run `npm ci --prefix web`. Start the API, worker, and UI in separate terminals from the repository root.

```sh
.venv/bin/python -m uvicorn studio.api:app --host 127.0.0.1 --port 8000
```

```sh
HF_HOME="$PWD/.cache/huggingface" .venv/bin/python -m studio.worker
```

```sh
npm --prefix web run dev
```

Open [Localization Studio](http://127.0.0.1:3000). Choose a language and voice, upload an English MP4, review the translation, and generate the dub. The original and localized videos play side by side. The MP4 and SRT buttons export the selected current output.

Projects, transcript edits, and job progress persist in `.studio-data/`. To use another location, give the API and worker the same `STUDIO_DATA_DIR`. Keep one worker per data directory. Restarting the worker resumes interrupted jobs, using saved extraction and transcription results when available.

### Optional lip-sync

The local mock uses the dubbed video as its output and is labeled **Mock · dubbed only**. For hosted lip-sync, set `SYNC_API_KEY` in both the API and worker environments, then restart them. Use a key from a free Sync Labs workspace with generation access. The studio checks the plan and remaining allowance before sending the original video and generated audio. Free outputs carry the Sync watermark. The dubbed export stays available while lip-sync runs or if it fails. [Sync free trial](https://sync.so/docs/free-trial) · [Direct file upload API](https://sync.so/docs/api-reference/api/generate-api/create-with-files)

## Dub a video from the CLI

Use a short English talking-head MP4 with clear speech. Prepare a transcript, then edit each segment's `translated_text` in the JSON before rendering.

```sh
python -m studio prepare sample.mp4 --language hi --transcript artifacts/hindi.json
python -m studio render artifacts/hindi.json --output artifacts/hindi
```

For Spanish, use `--language es` and new transcript and output paths. The default voices are `hf_alpha` (Hindi) and `ef_dora` (Spanish). Use `--voice` on `render` to select another Kokoro voice for that language.

The output directory contains `dubbed.mp4` and UTF-8 `dubbed.srt`. The CLI pads gaps with silence and speeds up speech by up to 20% when needed. If a line still exceeds its slot, shorten the flagged translation and rerun `render`. Use a new output directory to keep a previous export.

The running API lists its routes at [OpenAPI docs](http://127.0.0.1:8000/docs).
