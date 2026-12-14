# AI Video Localization Studio

Localize a single-speaker English MP4 of up to 15 seconds into Hindi or Spanish on Apple Silicon. MLX Whisper transcribes the audio, MarianMT translates it, and Kokoro speaks the reviewed translation. FFmpeg preserves the visual content and replaces the original soundtrack.

## Quick start on Apple Silicon

The web studio runs on your Mac with Python 3.12, Node.js 22 or 24, FFmpeg, and eSpeak NG. You can create a dub and export subtitles with this setup. Lip-sync providers are optional.

### 1. Install dependencies

If you already have the repository locally, start from its root and skip the clone. The Homebrew and PATH commands below use Node.js 24.

```sh
git clone https://github.com/Hrithik0112/AI-Video-Localization-Studio.git
cd AI-Video-Localization-Studio
brew install python@3.12 node@24 ffmpeg espeak-ng
export PATH="$(brew --prefix node@24)/bin:$PATH"
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --prefix web
```

### 2. Start the API, worker, and web app

Run this from the repository root to start all three services in one terminal.

```sh
./scripts/dev.sh
```

Press **Ctrl+C** to stop them together. The first processing job downloads the transcription, translation, and speech weights to `.cache/huggingface/`. Subsequent jobs reuse them.

<details>
<summary>Start the services separately</summary>

Run one command per terminal from the repository root.

```sh
# Terminal 1 · FastAPI
.venv/bin/python -m uvicorn studio.api:app --host 127.0.0.1 --port 8000
```

```sh
# Terminal 2 · Background worker
HF_HOME="$PWD/.cache/huggingface" .venv/bin/python -m studio.worker
```

```sh
# Terminal 3 · Next.js (use your existing Node.js PATH if Node is already available)
export PATH="$(brew --prefix node@24)/bin:$PATH"
npm --prefix web run dev
```

</details>

### 3. Localize a clip

Open the [landing page](http://127.0.0.1:3000) and choose **Open studio**, or go directly to the [studio](http://127.0.0.1:3000/studio). Choose a language and voice, upload an English MP4 up to 15 seconds and 100 MB, review the translation, and generate the dub. Compare both versions in the browser and download the current MP4 and SRT.

Use **Check timing** on a transcript row to measure its current text with the selected voice before generating the dub. The check shows whether the line fits its slot, needs adjacent silence, or needs to be shorter. The full render allocates shared gaps across neighboring lines.

Use **Regenerate segment** to save that row's edit and rebuild the dub. The worker reuses cached speech for unchanged translations in the same voice. A line that exceeds its time slot can use adjacent transcript gaps without overlapping its neighbors. If it still runs long at maximum speed, the affected row shows how much shorter the speech needs to be. The first render of an older project fills any missing speech cache.

Use **New project** in the project sidebar to start another upload. Collapse the sidebar to give the previews and transcript more room. The pencil and trash icons beside the project title rename or delete the selected project. Delete is available after any active job finishes. Use **Studio guide** in the header for a walkthrough.

If the web app opens but project requests fail, check the API at `curl -fsS http://127.0.0.1:8000/health`. If a job stays queued, check the worker logs in the terminal. If you start the services separately with a custom `STUDIO_DATA_DIR`, set the same path for the API and worker.

## Local lip-sync for testing

Install Wav2Lip in a separate environment from the repository root.

```sh
mkdir -p .cache
git clone https://github.com/Rudrabha/Wav2Lip.git .cache/Wav2Lip
python3.12 -m venv .cache/wav2lip-venv
.cache/wav2lip-venv/bin/python -m pip install -r requirements-wav2lip.txt
```

Download a Wav2Lip checkpoint and save it as `.cache/wav2lip.pth`. Save the S3FD face-detector checkpoint as `.cache/Wav2Lip/face_detection/detection/sfd/s3fd.pth`. The upstream model is for personal, academic, or research use. [Wav2Lip weights and terms](https://github.com/Rudrabha/Wav2Lip#non-commercial-open-source-version)

The API and worker discover the paths above automatically. If you installed elsewhere, export the variables below with your actual paths before launching the studio. If you start the services separately, set them in both the API and worker terminals. Restart the studio after setup.

```sh
export WAV2LIP_DIR="$PWD/.cache/Wav2Lip"
export WAV2LIP_PYTHON="$PWD/.cache/wav2lip-venv/bin/python"
export WAV2LIP_CHECKPOINT="$PWD/.cache/wav2lip.pth"
```

After generating a dub, choose **Local Wav2Lip** and run it. It becomes the default provider once configured and runs on the Mac without a Sync account. Use a clear, front-facing clip with one face visible throughout. The Processing panel shows elapsed time during inference and switches to rendering when inference finishes. Local output is up to 540p. The **Local mock** option is also available for checking the UI and returns the original dub.

## Sync Labs for the final demo

Review the local output first, then use your own or a consented talking-head clip for the final demo. Export `SYNC_API_KEY` before launching the studio, or set it in both the API and worker terminals if you start them separately. In the same project, select **Sync Labs**, approve the media upload, and submit once. The studio checks that the account is on the free plan and has allowance remaining. Free outputs carry the Sync watermark. The dubbed export stays available while lip-sync runs or if it fails. [Sync free trial](https://sync.so/docs/free-trial) · [Direct file upload API](https://sync.so/docs/api-reference/api/generate-api/create-with-files)

For a walkthrough, show the original English clip, review a Hindi or Spanish line in the transcript, regenerate it, compare the dubbed and lip-synced previews, and download the MP4 and translated SRT.

## High-level architecture

```mermaid
flowchart LR
    Web["Next.js<br/>Landing and studio"] --> API["FastAPI"]
    API <--> DB[("SQLite<br/>Projects and jobs")]
    API <--> Files[("Local media<br/>Uploads and exports")]
    DB <--> Worker["Python worker"]
    Files <--> Worker
    Worker --> Pipeline["Local dubbing<br/>Whisper · MarianMT<br/>Kokoro · FFmpeg"]
    Worker --> Wav2Lip["Wav2Lip<br/>Local lip-sync"]
    Worker -.->|"Opt-in"| Sync["Sync Labs<br/>Hosted lip-sync"]
```

SQLite holds project records, transcript segments, and job history. The worker reads and writes media under `.studio-data/` and reuses completed extraction, transcription, and speech after a restart. Hosted retries with a known provider ID poll the existing job.

## User flow

```mermaid
flowchart TD
    Start([Open studio]) --> Language[Choose Hindi or Spanish and a voice]
    Language --> Upload[Upload an English MP4 up to 15 seconds]
    Upload --> Validate{File is valid?}
    Validate -- No --> Fix[Choose a supported MP4]
    Fix --> Upload
    Validate -- Yes --> Process[Transcribe and translate]
    Process --> Review[Review transcript and translated segments]
    Review --> Edit{Change a translation?}
    Edit -- Yes --> Regenerate[Save edit and regenerate that segment]
    Regenerate --> Fit
    Edit -- No --> Dub[Generate dub]
    Dub --> Fit{Does the dub fit?}
    Fit -- No --> Shorten[Shorten the flagged line and regenerate]
    Shorten --> Fit
    Fit -- Yes --> Preview[Preview dubbed video and compare with original]
    Preview --> LipSync{Need lip-sync?}
    LipSync -- Yes --> Provider[Run local Wav2Lip or opt-in Sync Labs]
    Provider --> Export[Download MP4 and SRT]
    LipSync -- No --> Export
```

## Model terms

- Transcription uses a local MLX conversion of OpenAI Whisper. [MLX checkpoint](https://huggingface.co/mlx-community/whisper-base.en-mlx) · [Whisper license](https://github.com/openai/whisper/blob/main/LICENSE)
- MarianMT translation and Kokoro speech weights are published under Apache 2.0. [Hindi checkpoint](https://huggingface.co/Helsinki-NLP/opus-mt-en-hi) · [Spanish checkpoint](https://huggingface.co/Helsinki-NLP/opus-mt-en-es) · [Kokoro model card](https://huggingface.co/hexgrad/Kokoro-82M)

## Dub a video from the CLI

Use a short English talking-head MP4 with clear speech. Run the CLI from the repository root. After preparing the transcript, edit each segment's `translated_text` before rendering.

```sh
export HF_HOME="$PWD/.cache/huggingface"
.venv/bin/python -m studio prepare sample.mp4 --language hi --transcript artifacts/hindi.json
.venv/bin/python -m studio render artifacts/hindi.json --output artifacts/hindi
```

For Spanish, use `--language es` and new transcript and output paths. The default voices are `hf_alpha` (Hindi) and `ef_dora` (Spanish). Use `--voice` on `render` to select another Kokoro voice for that language.

The output directory contains `dubbed.mp4` and UTF-8 `dubbed.srt`. The CLI pads gaps with silence and speeds up speech by up to 20% when needed. If adjacent gaps cannot accommodate an overrun, shorten the flagged translation and rerun `render`. Use a new output directory to keep a previous export.

The running API lists its routes at [OpenAPI docs](http://127.0.0.1:8000/docs).
