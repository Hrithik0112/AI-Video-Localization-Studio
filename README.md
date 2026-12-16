# AI Video Localization Studio

Dub short English videos into Hindi or Spanish on Apple Silicon. Review the translated transcript, check each line against its time slot with the selected voice, and export a dubbed MP4 and translated SRT.

![Localization Studio landing page with the language preview](docs/images/landing-page.webp)

## Quick start

Requires an Apple Silicon Mac, Python 3.12, Node.js 22 or 24, FFmpeg, and eSpeak NG. Install dependencies and start the studio from the repository root.

```sh
brew install python@3.12 node@24 ffmpeg espeak-ng
export PATH="$(brew --prefix node@24)/bin:$PATH"
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --prefix web
./scripts/dev.sh
```

Open the [local studio](http://127.0.0.1:3000/studio). The launcher starts the web app, API, and worker. The first job downloads model weights, and later jobs reuse the local cache.

## Workflow

- **Upload** a single-speaker English MP4 up to 15 seconds and 100 MB. Choose a target language and voice.
- **Review** the transcript. The worker measures the initial translation with the selected voice and tries shorter alternatives when a line runs long. Use **Check timing** after editing a line or changing voices.
- **Generate and export** the dub, compare it with the original, and download the MP4 and SRT. Use **Regenerate segment** after editing one line.

## System architecture

![The Next.js studio calls FastAPI. The API and Python worker share SQLite and local files. The worker runs local models and can send media to Sync Labs with approval.](docs/images/system-architecture.png)

[Editable Excalidraw diagram](docs/images/system-architecture.excalidraw)

The worker runs MLX Whisper, MarianMT, Kokoro, and FFmpeg locally. Projects and outputs are stored under `.studio-data/` by default.

## Optional lip-sync

- **Local Wav2Lip** runs on your Mac. On CPU, it detects faces on smaller frames and retries missed faces at full size. Use it with a clear, front-facing speaker. The Processing panel shows elapsed time during inference.
- **Sync Labs** requires `SYNC_API_KEY` in the API and worker environments. The studio uploads media only after you approve it. The dubbed MP4 and SRT remain available if lip-sync fails.

<details>
<summary>Set up Local Wav2Lip</summary>

```sh
mkdir -p .cache
git clone https://github.com/Rudrabha/Wav2Lip.git .cache/Wav2Lip
python3.12 -m venv .cache/wav2lip-venv
.cache/wav2lip-venv/bin/python -m pip install -r requirements-wav2lip.txt
```

Save the Wav2Lip checkpoint as `.cache/wav2lip.pth` and the S3FD checkpoint as `.cache/Wav2Lip/face_detection/detection/sfd/s3fd.pth`. Restart the studio and select **Local Wav2Lip**. For a custom installation, set `WAV2LIP_DIR`, `WAV2LIP_PYTHON`, and `WAV2LIP_CHECKPOINT` in the API and worker environments. [Upstream weights and terms](https://github.com/Rudrabha/Wav2Lip#non-commercial-open-source-version)

</details>

<details>
<summary>Run from the CLI</summary>

```sh
export HF_HOME="$PWD/.cache/huggingface"
.venv/bin/python -m studio prepare sample.mp4 --language hi --transcript artifacts/hindi.json
.venv/bin/python -m studio render artifacts/hindi.json --output artifacts/hindi
```

Edit `translated_text` in the transcript before rendering. The target language codes are `hi` (Hindi) and `es` (Spanish). Use `--voice` on `render` to choose a different voice for the target language.

</details>
