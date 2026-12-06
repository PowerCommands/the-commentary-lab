# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Probe model tensor compatibility and attribute bundle and memory footprint."""

import argparse
import gc
import io
import json
import statistics
import subprocess
import tracemalloc
import wave
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter

import numpy as np

from commentary_lab.kokoro import DEFAULT_MODEL_DIR, GRAPH_LEVELS, SAMPLE_RATE, write_pcm_wav

from .benchmark_optimization import BUNDLE, REFERENCE, RESULTS, distribution_sizes, model_files
from .benchmark_runtime import process_counters
from .download_kokoro import model_manifest
from .evaluate_kokoro import PASSAGES
from .runtime_regression import VOICES

PROBE = """
import json
import sys
from pathlib import Path

def report(stage, **fields):
    print(json.dumps({"stage": stage, **fields}), flush=True)
    if not sys.stdin.readline():
        raise SystemExit(1)

configuration = json.loads(sys.argv[1])
report("interpreter")
import numpy as np
import onnxruntime as ort
report("numpy_and_ort", numpy=np.__version__, onnxruntime=ort.__version__)
from commentary_lab.kokoro import CpuExecution, Kokoro
engine = Kokoro(Path(configuration["directory"]), "cpu", model_name=configuration["model"],
                cpu=CpuExecution(graph=configuration["graph"]))
report("session", provider=engine.session.get_providers(),
       inputs={value.name: value.type for value in engine.session.get_inputs()},
       outputs={value.name: value.type for value in engine.session.get_outputs()})
for voice in ("af_heart", "bm_george"):
    engine.phonemize("Ready.", voice)
report("english_frontend")
for voice in configuration["voices"]:
    for kind, text in configuration["passages"].items():
        try:
            chunks = list(engine.synthesize(text, voice))
            samples = sum(chunk.size for chunk in chunks)
            invalid = sum(int(np.count_nonzero(~np.isfinite(chunk))) for chunk in chunks)
            report(kind, voice=voice, frames=samples, chunks=len(chunks), invalid_frames=invalid)
            del chunks
        except Exception as error:
            report(kind, voice=voice, error=type(error).__name__, detail=str(error))
report("after_audio")
"""


def probe(
    bundle: Path, model_dir: Path, model: str, temp: Path, graph: str,
    inference_timeout: int,
) -> dict:
    """Measure resident memory while running a verified graph directly on the private Python."""
    from commentary_lab.worker import verify_assets

    manifest = temp / "manifest.txt"
    manifest.write_text(model_manifest(model), encoding="ascii")
    verify_assets(model_dir, manifest)
    config = {"directory": str(model_dir.resolve()), "model": model, "graph": graph,
              "voices": list(VOICES), "passages": PASSAGES}
    command = [str(bundle / "python/python.exe"), "-B", "-c", PROBE, json.dumps(config)]
    with (temp / "stderr.txt").open("w+", encoding="utf-8", errors="replace") as errors:
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=errors, text=True) as process:
            lines: Queue = Queue()

            def read() -> None:
                for line in process.stdout:
                    lines.put(line)
                lines.put(None)

            reader = Thread(target=read, daemon=True)
            reader.start()
            rows = []
            timed_out = False
            timeout = 45
            try:
                while (line := lines.get(timeout=timeout)) is not None:
                    stage = json.loads(line)
                    rows.append({**stage, **process_counters(process.pid)})
                    if stage["stage"] == "english_frontend":
                        timeout = inference_timeout
                    process.stdin.write("\n")
                    process.stdin.flush()
            except Empty:
                timed_out = True
                process.kill()
            finally:
                if process.poll() is None:
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                reader.join(timeout=5)
        errors.seek(0)
        return {"stages": rows, "exit_code": process.returncode, "timed_out": timed_out,
                "graph": graph, "inference_timeout_seconds": inference_timeout,
                "diagnostics": errors.read()}


def _reference_encode(target: io.BytesIO, samples: np.ndarray) -> None:
    with wave.open(target, "wb") as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        if not np.isfinite(samples).all():
            raise ValueError("Invalid benchmark samples.")
        pcm = np.rint(samples * 32768).clip(-32768, 32767).astype("<i2")
        wav.writeframesraw(pcm.tobytes())


def encoding() -> dict:
    """Compare the POC 03 conversion with current PCM packing on identical samples."""
    generator = np.random.default_rng(42)
    results = {}
    for size in (48_000, 480_000, 7_440_000):
        samples = generator.standard_normal(size, dtype=np.float32)
        reference = io.BytesIO()
        _reference_encode(reference, samples)
        cases = {}
        for name, encode in (("reference", _reference_encode),
                             ("current", lambda target, data: write_pcm_wav(target, iter((data,))))):
            durations, peaks = [], []
            for _ in range(10):
                target = io.BytesIO()
                gc.collect()
                tracemalloc.start()
                try:
                    started = perf_counter()
                    encode(target, samples)
                    durations.append(perf_counter() - started)
                    peaks.append(tracemalloc.get_traced_memory()[1])
                finally:
                    tracemalloc.stop()
                if target.getvalue() != reference.getvalue():
                    raise ValueError("PCM bytes differ from the reference conversion.")
            cases[name] = {"median_seconds": statistics.median(durations), "seconds": durations,
                           "max_traced_bytes": max(peaks)}
        results[str(size)] = cases
    return {"seed": 42, "frames": results}


def main() -> int:
    """Write bundle file sizes, private-process probes and PCM timing as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, action="append")
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--model", choices=model_files(), action="append")
    parser.add_argument("--graph", choices=GRAPH_LEVELS, default="all")
    parser.add_argument("--inference-timeout", type=int, default=120,
                        help="Seconds to wait for each direct synthesis result.")
    parser.add_argument("--output", type=Path, default=RESULTS / "footprint.json")
    args = parser.parse_args()
    if args.inference_timeout < 1:
        parser.error("--inference-timeout must be positive.")
    bundles = args.bundle or [BUNDLE]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    results = {"distributions": {bundle.name: distribution_sizes(bundle) for bundle in bundles},
               "encoding": encoding(), "models": {}}
    with TemporaryDirectory(dir=args.output.parent) as temp:
        for model in args.model or [REFERENCE]:
            results["models"][model] = probe(
                bundles[0], args.model_dir, model, Path(temp), args.graph, args.inference_timeout
            )
            print(f"Probed {model}.", flush=True)
            args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
