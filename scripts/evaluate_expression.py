# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Generate, benchmark, or verify the local POC 02 listening package."""

from __future__ import annotations

import argparse
import json
import logging
import platform
import subprocess
from datetime import datetime
from importlib.metadata import distributions
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

from commentary_lab.expression import ExpressionProfile, SpeechSegment, render_expression
from commentary_lab.kokoro import (
    DEFAULT_MODEL_DIR,
    DEFAULT_VOICE,
    SAMPLE_RATE,
    THREADS,
    Kokoro,
    KokoroError,
    write_wav,
)

from .download_kokoro import REVISION, sha256_file
from .evaluate_kokoro import PASSAGES, RUNS, WARMUPS, windows_memory
from .expression_cases import DIAGNOSTICS, DYNAMIC, PRIMARY, VOICES, Case, configuration
from .expression_review import inspect_wav, verify_package, write_review

SAMPLES_DIR = Path("output/audio/poc-02")
BENCHMARK_FILE = Path("output/benchmarks/kokoro-expression-cpu.json")


def _generate_sample(engine: Kokoro, output: Path, case: Case, voice: str) -> dict:
    import numpy as np

    primary = case.group == "profiles"
    relative = (
        Path("profiles", voice, f"{case.name}.wav") if primary
        else Path("diagnostics", case.group, voice, f"{case.name}.wav")
    )
    path = output / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = render_expression(engine.synthesize, case.segments, voice=voice, profile=case.profile)
    repeated = None
    if not primary:
        second = render_expression(engine.synthesize, case.segments, voice=voice, profile=case.profile)
        repeated = (
            rendered.segment_frames == second.segment_frames
            and rendered.pause_frames == second.pause_frames
            and np.array_equal(rendered.samples, second.samples)
        )
    write_wav(path, iter((rendered.samples,)))
    properties = inspect_wav(path, rendered.segment_frames, rendered.pause_frames)
    return {
        "id": f"{case.group}-{case.name}-{voice}",
        "group": case.group,
        "condition": case.name,
        "label": case.label,
        "voice": voice,
        "intended": case.intended,
        "original": case.original,
        "configuration": configuration(case.segments, case.profile),
        "technique": case.technique,
        "expected": case.expected,
        "path": relative.as_posix(),
        "phoneme_chunks_per_segment": [
            engine.phonemize(part.text, voice) for part in case.segments
        ],
        "segment_frames": rendered.segment_frames,
        "inserted_pause_frames": rendered.pause_frames,
        "repeat_identical": repeated,
        **properties,
    }


def generate_samples(engine: Kokoro, output: Path) -> None:
    """Render the profile grid and repeat every diagnostic to test reproducibility."""
    samples = []
    for voice in VOICES:
        for case in PRIMARY + DIAGNOSTICS:
            samples.append(_generate_sample(engine, output, case, voice))
        print(f"Generated {len(PRIMARY)} primary and {len(DIAGNOSTICS)} diagnostic takes for {voice}.",
              flush=True)
    write_review(output, samples)
    print(output / "index.html")


def _measure(
    engine: Kokoro, segments: tuple[SpeechSegment, ...], profile: ExpressionProfile
) -> dict:
    calls = chunks = 0
    synthesis_seconds = 0.0
    first_chunk_seconds = None

    def timed_synthesis(text: str, voice: str, speed: float) -> list[NDArray[np.float32]]:
        nonlocal calls, chunks, synthesis_seconds, first_chunk_seconds
        calls += 1
        started = perf_counter()
        result = []
        for chunk in engine.synthesize(text, voice, speed):
            if first_chunk_seconds is None:
                first_chunk_seconds = perf_counter() - request_started
            result.append(chunk)
        synthesis_seconds += perf_counter() - started
        chunks += len(result)
        return result

    request_started = perf_counter()
    rendered = render_expression(timed_synthesis, segments, voice=DEFAULT_VOICE, profile=profile)
    total_seconds = perf_counter() - request_started
    duration = rendered.samples.size / SAMPLE_RATE
    return {
        "synthesis_seconds": synthesis_seconds,
        "assembly_seconds": total_seconds - synthesis_seconds,
        "total_seconds": total_seconds,
        "first_chunk_seconds": first_chunk_seconds,
        "audio_seconds": duration,
        "rtf": total_seconds / duration,
        "synthesis_calls": calls,
        "inference_chunks": chunks,
    }


def benchmark(engine: Kokoro, model_dir: Path, load_seconds: float, output: Path) -> None:
    """Measure a fresh process's first take and repeated warm CPU delivery."""
    standard = ExpressionProfile()
    cold_segments = (SpeechSegment(PASSAGES["short"]),)
    cold = _measure(engine, cold_segments, standard)
    conditions = {"poc-01-medium": ((SpeechSegment(PASSAGES["medium"]),), standard)}
    for case in DYNAMIC:
        if case.name in ("single", "segmented", "combined"):
            conditions[f"dynamic-{case.name}"] = (case.segments, case.profile)

    warmups = {name: [] for name in conditions}
    measured = {name: [] for name in conditions}
    # Interleave the conditions to distribute changes in background load.
    for index in range(WARMUPS + RUNS):
        destination = warmups if index < WARMUPS else measured
        for name, (segments, profile) in conditions.items():
            destination[name].append(_measure(engine, segments, profile))
    memory = windows_memory(False)
    assets = ("onnx/model.onnx", "tokenizer.json", f"voices/{DEFAULT_VOICE}.bin")
    report = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "packages": {dist.metadata["Name"]: dist.version for dist in distributions()},
        "providers": engine.session.get_providers(),
        "model": "Kokoro-82M v1.0 ONNX, FP32",
        "model_revision": REVISION,
        "asset_sha256": {asset: sha256_file(model_dir / asset) for asset in assets},
        "voice": DEFAULT_VOICE,
        "intra_op_threads": THREADS,
        "model_load_seconds": load_seconds,
        "cold_short": {"configuration": configuration(cold_segments, standard), **cold},
        "cases": {
            name: {
                "configuration": configuration(segments, profile),
                "warmups": warmups[name],
                "measured": measured[name],
            }
            for name, (segments, profile) in conditions.items()
        },
        "memory": memory,
    }
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(output)


def main() -> int:
    """Run one CPU-only procedure using locally installed assets."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("samples", "verify", "benchmark"))
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--output", type=Path, help="Listening package directory or benchmark JSON.")
    args = parser.parse_args()
    output = args.output or (BENCHMARK_FILE if args.mode == "benchmark" else SAMPLES_DIR)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    try:
        if args.mode == "verify":
            primary, diagnostics = verify_package(output)
            print(f"Verified the review page and {primary} primary and {diagnostics} diagnostic WAVs.")
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            started = perf_counter()
            engine = Kokoro(args.model_dir, "cpu")
            load_seconds = perf_counter() - started
            if args.mode == "samples":
                generate_samples(engine, output)
            else:
                benchmark(engine, args.model_dir, load_seconds, output)
    except (OSError, ValueError, KokoroError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Expression evaluation failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
