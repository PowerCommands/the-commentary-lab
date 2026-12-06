# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Generate POC 01 listening samples or measure local Kokoro inference."""

import argparse
import json
import logging
import os
import platform
import subprocess
from datetime import datetime
from importlib.metadata import distributions
from pathlib import Path
from time import perf_counter

from commentary_lab.kokoro import (
    DEFAULT_MODEL_DIR,
    DEFAULT_VOICE,
    SAMPLE_RATE,
    THREADS,
    Kokoro,
    KokoroError,
    write_wav,
)

SAMPLES = {
    "A-neutral": (
        "Welcome to The Commentary Lab. Today we are exploring how artificial "
        "intelligence and speech synthesis can create natural, expressive, and "
        "engaging spoken content."
    ),
    "B-sports": (
        "An incredible performance tonight! He came into this contest as the "
        "underdog, but his determination, precision, and relentless pressure "
        "have completely changed the course of the fight."
    ),
    "C-statistics": (
        "At twenty-eight years of age, he enters the arena with a professional "
        "record of twenty-four wins, three losses, and eighteen victories by "
        "knockout. Standing six feet two inches tall, he weighs in at two "
        "hundred and fifteen pounds."
    ),
}
VOICES = ("af_heart", "af_bella", "am_fenrir", "am_michael", "bf_emma", "bm_george")
PASSAGES = {
    "short": "And that is the final bell tonight!",
    "medium": SAMPLES["B-sports"],
    "long": " ".join(SAMPLES.values()),
}
DIAGNOSTICS = {
    "names-and-digits": "Jordan Taylor meets Siobhan O'Connor. Round 2 begins at 8:05.",
    "names-and-digits-normalized": (
        "Jordan Taylor meets [Siobhan](/ʃəvˈɔn/) [O'Connor](/Okˈɑnəɹ/). "
        "Round two begins at eight oh five."
    ),
    "with-punctuation": "Wait, listen. The arena is quiet! Is the fight over?",
    "without-punctuation": "Wait listen the arena is quiet is the fight over",
}
WARMUPS = 1
RUNS = 5


def generate_samples(engine: Kokoro, output: Path) -> None:
    """Write the reference grid, speed variations, and diagnostic samples."""
    for voice in VOICES:
        directory = output / voice
        directory.mkdir(parents=True, exist_ok=True)
        for label, script in SAMPLES.items():
            path = directory / f"{label}-1.00x.wav"
            write_wav(path, engine.synthesize(script, voice))
            print(path)
    for voice in (DEFAULT_VOICE, "bm_george"):
        for speed in (0.85, 1.15):
            path = output / voice / f"B-sports-{speed:.2f}x.wav"
            write_wav(path, engine.synthesize(SAMPLES["B-sports"], voice, speed))
            print(path)
    diagnostics = output / "diagnostics"
    diagnostics.mkdir(parents=True, exist_ok=True)
    for name, script in DIAGNOSTICS.items():
        path = diagnostics / f"{name}.wav"
        write_wav(path, engine.synthesize(script))
        print(path)


def measure(engine: Kokoro, script: str) -> dict[str, float | int]:
    """Measure phonemization and inference through the final audio chunk."""
    started = perf_counter()
    chunks = engine.synthesize(script, DEFAULT_VOICE, 1.0)
    first = next(chunks)
    time_to_first = perf_counter() - started
    frames = first.size
    count = 1
    for chunk in chunks:
        frames += chunk.size
        count += 1
    elapsed = perf_counter() - started
    duration = frames / SAMPLE_RATE
    return {
        "first_chunk_seconds": time_to_first,
        "synthesis_seconds": elapsed,
        "audio_seconds": duration,
        "rtf": elapsed / duration,
        "chunks": count,
    }


def windows_memory(gpu: bool) -> dict[str, int | None]:
    """Read Windows peak process RAM and post-inference dedicated GPU memory."""
    if os.name != "nt":
        return {"peak_working_set_bytes": None, "dedicated_gpu_bytes_after_runs": None}
    script = (
        f"$process = Get-Process -Id {os.getpid()}; "
        "$r = @{peak_working_set_bytes=$process.PeakWorkingSet64; "
        "dedicated_gpu_bytes_after_runs=$null}; "
    )
    if gpu:
        script += (
            f"$samples = (Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage' "
            f"-ErrorAction SilentlyContinue).CounterSamples | "
            f"Where-Object InstanceName -like 'pid_{os.getpid()}_*'; "
            "$r.dedicated_gpu_bytes_after_runs = "
            "($samples | Measure-Object RawValue -Sum).Sum; "
        )
    script += "$r | ConvertTo-Json -Compress"
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, check=True, text=True, timeout=15,
    )
    return json.loads(result.stdout)


def benchmark(engine: Kokoro, device: str, load_seconds: float, output: Path) -> None:
    """Save one process's cold measurement and repeated warm measurements."""
    cold = measure(engine, PASSAGES["short"])
    cases = {}
    for length, script in PASSAGES.items():
        warmups = [measure(engine, script) for _ in range(WARMUPS)]
        measured = [measure(engine, script) for _ in range(RUNS)]
        cases[length] = {"text": script, "warmups": warmups, "measured": measured}
    report = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "packages": {dist.metadata["Name"]: dist.version for dist in distributions()},
        "providers": engine.session.get_providers(),
        "model": "Kokoro-82M v1.0 ONNX, FP32",
        "voice": DEFAULT_VOICE,
        "speed": 1.0,
        "intra_op_threads": THREADS,
        "model_load_seconds": load_seconds,
        "cold_short": cold,
        "cases": cases,
        "memory": windows_memory(device == "gpu"),
    }
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(output)


def main() -> int:
    """Run the listening sample or benchmark procedure."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("samples", "benchmark"))
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--device", choices=("cpu", "gpu"), default="cpu")
    parser.add_argument("--output", type=Path, help="Sample directory or benchmark JSON.")
    args = parser.parse_args()
    defaults = {
        "samples": Path("output/audio/poc-01"),
        "benchmark": Path(f"output/benchmarks/kokoro-{args.device}.json"),
    }
    output = args.output or defaults[args.mode]
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        started = perf_counter()
        engine = Kokoro(args.model_dir, args.device)
        load_seconds = perf_counter() - started
        if args.mode == "samples":
            generate_samples(engine, output)
        else:
            benchmark(engine, args.device, load_seconds, output)
    except (OSError, ValueError, KokoroError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Evaluation failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
