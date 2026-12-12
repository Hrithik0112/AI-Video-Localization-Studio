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

Use **Regenerate segment** to save that row's edit and rebuild the dub. The worker reuses cached speech for unchanged translations in the same voice. If speech still runs long at the maximum tempo adjustment, the affected row shows the generated duration and available time so you can shorten it. The first render of an older project fills any missing speech cache.

## Local lip-sync for testing

Install Wav2Lip in a separate environment on your Mac. Download a Wav2Lip checkpoint from the upstream instructions and save it as `.cache/wav2lip.pth`. Place the S3FD face-detector checkpoint in the checkout at `face_detection/detection/sfd/s3fd.pth`. The upstream model is for personal, academic, or research use. [Wav2Lip weights and terms](https://github.com/Rudrabha/Wav2Lip#non-commercial-open-source-version)

```sh
mkdir -p .cache
git clone https://github.com/Rudrabha/Wav2Lip.git .cache/Wav2Lip
python3.12 -m venv .cache/wav2lip-venv
.cache/wav2lip-venv/bin/python -m pip install -r requirements-wav2lip.txt
```

The API and worker discover the paths above automatically. If you installed elsewhere, set the variables below to your actual paths in both terminals. Restart both processes after setup.

```sh
export WAV2LIP_DIR="$PWD/.cache/Wav2Lip"
export WAV2LIP_PYTHON="$PWD/.cache/wav2lip-venv/bin/python"
export WAV2LIP_CHECKPOINT="$PWD/.cache/wav2lip.pth"
```

After generating a dub, choose **Local Wav2Lip** and run it. It becomes the default provider once configured and runs on the Mac without a Sync account. Use a clear, front-facing clip with one face visible throughout. CPU inference can take longer than dubbing and produces a preview at up to 540p. The **Local mock** option is also available for checking the UI and returns the original dub.

## Sync Labs for the final demo

Review the local output first, then use your own or a consented talking-head clip for the final demo. Set `SYNC_API_KEY` in both the API and worker environments and restart them. In the same project, select **Sync Labs**, approve the media upload, and submit once. The studio checks that the account is on the free plan and has allowance remaining. Free outputs carry the Sync watermark. The dubbed export stays available while lip-sync runs or if it fails. [Sync free trial](https://sync.so/docs/free-trial) · [Direct file upload API](https://sync.so/docs/api-reference/api/generate-api/create-with-files)

For a walkthrough, show the original English clip, review a Hindi or Spanish line in the transcript, regenerate it, compare the dubbed and lip-synced previews, and download the MP4 and translated SRT.

## Architecture and model terms

The Next.js studio polls FastAPI for project and job updates. One Python worker per data directory claims jobs from SQLite and runs Whisper, MarianMT, Kokoro, FFmpeg, and the selected lip-sync provider. Projects, intermediate files, and job history persist in `.studio-data/`. The API and worker must use the same `STUDIO_DATA_DIR` if you override it. Worker restarts reuse completed extraction, transcription, and speech. Hosted retries with a known provider ID poll the existing job.

- Transcription uses a local MLX conversion of OpenAI Whisper. [MLX checkpoint](https://huggingface.co/mlx-community/whisper-base.en-mlx) · [Whisper license](https://github.com/openai/whisper/blob/main/LICENSE)
- MarianMT translation and Kokoro speech weights are published under Apache 2.0. [Hindi checkpoint](https://huggingface.co/Helsinki-NLP/opus-mt-en-hi) · [Spanish checkpoint](https://huggingface.co/Helsinki-NLP/opus-mt-en-es) · [Kokoro model card](https://huggingface.co/hexgrad/Kokoro-82M)

## Dub a video from the CLI

Use a short English talking-head MP4 with clear speech. Prepare a transcript, then edit each segment's `translated_text` in the JSON before rendering.

```sh
python -m studio prepare sample.mp4 --language hi --transcript artifacts/hindi.json
python -m studio render artifacts/hindi.json --output artifacts/hindi
```

For Spanish, use `--language es` and new transcript and output paths. The default voices are `hf_alpha` (Hindi) and `ef_dora` (Spanish). Use `--voice` on `render` to select another Kokoro voice for that language.

The output directory contains `dubbed.mp4` and UTF-8 `dubbed.srt`. The CLI pads gaps with silence and speeds up speech by up to 20% when needed. If a line still exceeds its slot, shorten the flagged translation and rerun `render`. Use a new output directory to keep a previous export.

The running API lists its routes at [OpenAPI docs](http://127.0.0.1:8000/docs).
