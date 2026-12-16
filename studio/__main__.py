import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from studio.models import LANGUAGES, StudioError, Transcript
from studio.pipeline import localize, render


def main() -> int:
    parser = argparse.ArgumentParser(description="Localize short English MP4 videos.")
    commands = parser.add_subparsers(dest="command", required=True)

    prepare_command = commands.add_parser("prepare", help="Extract, transcribe, and translate a video.")
    prepare_command.add_argument("video", type=Path)
    prepare_command.add_argument("--language", choices=LANGUAGES, required=True)
    prepare_command.add_argument("--transcript", type=Path, required=True, help="New editable JSON file")

    render_command = commands.add_parser("render", help="Dub a video from a reviewed transcript.")
    render_command.add_argument("transcript", type=Path)
    render_command.add_argument("--output", type=Path, required=True, help="New MP4/SRT output directory")
    render_command.add_argument("--voice", help="Kokoro voice ID (defaults to the first voice for the target language)")

    args = parser.parse_args()
    try:
        if args.command == "prepare":
            if args.transcript.exists():
                raise StudioError(f"Transcript already exists. Choose a new path: {args.transcript}")
            transcript = localize(args.video.resolve(), args.language)
            args.transcript.parent.mkdir(parents=True, exist_ok=True)
            with args.transcript.open("x", encoding="utf-8") as file:
                file.write(transcript.model_dump_json(indent=2) + "\n")
            print(f"Review translated_text in {args.transcript}, then run render.")
        else:
            transcript = Transcript.model_validate_json(args.transcript.read_text(encoding="utf-8"))
            render(transcript, args.output, args.voice)
            print(f"Exported {args.output / 'dubbed.mp4'} and {args.output / 'dubbed.srt'}.")
    except (StudioError, OSError, ValidationError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
