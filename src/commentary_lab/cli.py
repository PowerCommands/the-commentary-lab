# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Command-line entry point for local Kokoro-82M synthesis."""

import argparse
import logging
from pathlib import Path

from commentary_lab.kokoro import (
    DEFAULT_MODEL_DIR,
    DEFAULT_VOICE,
    Kokoro,
    KokoroError,
    list_voices,
    write_wav,
)


def main(argv: list[str] | None = None) -> int:
    """List installed voices or synthesize the requested text to a WAV file."""
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--text", help="English text to synthesize.")
    inputs.add_argument(
        "--list-voices", action="store_true", help="List installed English voices."
    )
    parser.add_argument(
        "--voice", default=DEFAULT_VOICE, help=f"Voice ID (default: {DEFAULT_VOICE})."
    )
    parser.add_argument(
        "--speed", type=float, default=1.0, help="Speech speed, 0.5–2.0 (default: 1.0)."
    )
    parser.add_argument(
        "--output", type=Path, default=Path("output/audio/speech.wav"),
        help="Destination WAV (default: output/audio/speech.wav).",
    )
    parser.add_argument("--device", choices=("cpu", "gpu"), default="cpu", help="Default: CPU.")
    parser.add_argument(
        "--model-dir", type=Path, default=DEFAULT_MODEL_DIR,
        help="Local asset directory (default: models/kokoro-v1.0).",
    )
    args = parser.parse_args(argv)
    if args.list_voices:
        voices = list_voices(args.model_dir)
        if not voices:
            parser.exit(
                1, f"No English voices in {args.model_dir}. Run scripts/download_kokoro.py.\n"
            )
        print("\n".join(voices))
        return 0
    if not args.text.strip():
        parser.error("--text must contain spoken words or numbers.")
    if not 0.5 <= args.speed <= 2.0:
        parser.error("--speed must be between 0.5 and 2.0.")
    if args.output.suffix.lower() != ".wav":
        parser.error("--output must end in .wav.")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    try:
        engine = Kokoro(args.model_dir, args.device)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        chunks = engine.synthesize(args.text, args.voice, args.speed)
        seconds = write_wav(args.output, chunks)
    except (OSError, ValueError, KokoroError) as error:
        parser.exit(1, f"Synthesis failed: {error}\n")
    except ImportError as error:
        parser.exit(1, f"Missing runtime dependency: {error}. See the README setup.\n")
    print(f"Wrote {seconds:.2f} seconds to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
