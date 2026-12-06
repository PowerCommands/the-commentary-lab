# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Compare native .NET and Python FP32 workers on matched Windows CPU workloads."""

import argparse
import json
import os
import platform
import subprocess
from datetime import datetime
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter, sleep

from .benchmark_optimization import _cpu_mask, _host_trial, _topology, distribution_sizes
from .benchmark_runtime import process_counters
from .build_dotnet_runtime import DEFAULT_OUTPUT
from .evaluate_kokoro import PASSAGES
from .runtime_client import RuntimeClient
from .runtime_stability import _queued_controls
from .validate_runtime import _validate_wav

PYTHON_BUNDLE = Path("output/distribution/commentary-lab-win-x64-poc04-final")
PROFILES = ("default", "balanced", "low-impact", "performance")
WORKLOAD = {name: {"voice": voice, "speed": 1.0, "text": PASSAGES[name]}
            for name, voice in zip(("short", "medium", "long"),
                                   ("af_heart", "bm_george", "am_michael"), strict=True)}


def _nvidia_gpus() -> list[str] | None:
    try:
        result = subprocess.check_output(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                                         text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.splitlines()


def _measure(client: RuntimeClient, case: str) -> dict:
    pid = client.process.pid
    before = process_counters(pid)
    result, wav = client.synthesize(**WORKLOAD[case])
    after = process_counters(pid)
    if _validate_wav(wav) != result["audio_seconds"]:
        raise ValueError(f"WAV duration and metadata disagree for {case}.")
    cpu = after["cpu_seconds"] - before["cpu_seconds"]
    return {**result, "case": case, "wav_bytes": len(wav), "process": after,
            "worker_cpu_seconds": cpu, "logical_cpu_equivalents": cpu / result["playable_seconds"],
            "realtime_factor": result["playable_seconds"] / result["audio_seconds"]}


def _launch(bundle: Path, profile: str, warmups: int, repeats: int, *, qualify: bool = False) -> dict:
    options = () if profile == "default" else ("--cpu-profile", profile)
    with RuntimeClient(bundle, arguments=options) as client:
        started, _ = client.expect("starting")
        reached, ready = client.expect("ready")
        idle = process_counters(client.process.pid)
        first = _measure(client, "short")
        warm = [_measure(client, case) for _ in range(warmups) for case in WORKLOAD]
        measured = [_measure(client, case) for _ in range(repeats) for case in WORKLOAD]
        end = process_counters(client.process.pid)
        idle_start = perf_counter()
        sleep(1)
        idle_end = process_counters(client.process.pid)
        idle_cpu = (idle_end["cpu_seconds"] - end["cpu_seconds"]) / (perf_counter() - idle_start)
        controls = _queued_controls(client) if qualify else None
        shutdown = client.shutdown()
        return {"starts_in_seconds": started - client.started, "ready_in_seconds": reached - client.started,
                "ready": ready, "first_short": first, "warmups": warm, "measured": measured,
                "idle_process": idle, "final_process": end, "idle_logical_cpu_equivalents": idle_cpu,
                "shutdown_seconds": shutdown, "queue_controls": controls}


def _stats(values: list[float]) -> dict:
    p95 = quantiles(values, n=100, method="inclusive")[94] if len(values) > 1 else values[0]
    return {"median": median(values), "minimum": min(values), "maximum": max(values), "p95": p95}


def _summarize(launches: list[dict]) -> dict:
    result = {}
    for metric in ("starts_in_seconds", "ready_in_seconds", "shutdown_seconds", "idle_logical_cpu_equivalents"):
        result[metric] = _stats([item[metric] for item in launches])
    for metric in ("asset_verification_seconds", "model_load_seconds", "language_init_seconds"):
        result[metric] = _stats([run["ready"][metric] for run in launches])
    result["first_short_seconds"] = _stats([run["first_short"]["playable_seconds"] for run in launches])
    result["first_launch_ready_seconds"] = launches[0]["ready_in_seconds"]
    if len(launches) > 1:
        result["subsequent_launch_ready_seconds"] = _stats([run["ready_in_seconds"] for run in launches[1:]])
    result["idle_working_set_bytes"] = _stats([run["idle_process"]["working_set_bytes"] for run in launches])
    result["peak_working_set_bytes"] = _stats([run["final_process"]["peak_working_set_bytes"] for run in launches])
    if launches[0]["queue_controls"] is not None:
        result["queue_controls"] = {key: _stats([run["queue_controls"][key] for run in launches])
                                    for key in ("queued_ack_seconds", "queued_terminal_seconds",
                                                "active_ack_seconds", "active_terminal_seconds")}
    result["warm"] = {}
    for case in WORKLOAD:
        samples = [row for run in launches for row in run["measured"] if row["case"] == case]
        result["warm"][case] = {key: _stats([row[key] for row in samples])
                                for key in ("playable_seconds", "worker_cpu_seconds", "realtime_factor",
                                            "logical_cpu_equivalents", "first_waveform_seconds",
                                            "audio_seconds", "inference_chunks")}
    return result


def _compare_host(bundles: dict[str, Path], seconds: int, entities: int, cpus: int) -> dict:
    result = {"idle": _host_trial(None, seconds, cpus, entities)}
    for name, bundle in bundles.items():
        with RuntimeClient(bundle, arguments=("--cpu-profile", "balanced")) as client:
            _cpu_mask(client.process.pid, cpus)
            client.expect("starting")
            client.expect("ready")
            result[name] = _host_trial(client, seconds, cpus, entities)
            client.shutdown()
    return result


def _qualify_host(bundles: dict[str, Path], args: argparse.Namespace, result: dict) -> None:
    baseline = f"poc{args.baseline_phase:02}"
    routes = {"idle": None, **{profile: (bundles["dotnet"], profile) for profile in PROFILES},
              f"{baseline}-balanced": (bundles[baseline], "balanced")}
    raw: dict[str, list[dict]] = {name: [] for name in routes}
    result["coexistence"] = raw
    result["host_summary"] = {}
    names = list(routes)
    for index in range(args.host_trials):
        # Rotate the sequence to limit systematic scheduling drift across profiles.
        for name in names[index:] + names[:index]:
            route = routes[name]
            if route is None:
                row = _host_trial(None, args.host_seconds, args.host_cpus, args.entities)
            else:
                bundle, profile = route
                with RuntimeClient(bundle, arguments=("--cpu-profile", profile)) as client:
                    _cpu_mask(client.process.pid, args.host_cpus)
                    client.expect("starting")
                    client.expect("ready")
                    row = _host_trial(client, args.host_seconds, args.host_cpus, args.entities)
                    client.shutdown()
            raw[name].append(row)
            result["host_summary"][name] = _summarize_host(raw[name], args.host_seconds)
            _save(args.output, result)
            print(f"Recorded host trial {index + 1} for {name}.", flush=True)


def _summarize_host(runs: list[dict], seconds: int) -> dict:
    skipped, p95, completed = [], [], []
    for row in runs:
        skipped.append(sum(frame["skipped"] for frame in row["frames"]))
        p95.append(quantiles([frame["completion_lateness_seconds"] for frame in row["frames"]],
                             n=100, method="inclusive")[94])
        deadline = row["first_frame_seconds"] + seconds
        completed.append(sum(job["starts_at_seconds"] + job["playable_seconds"] <= deadline
                             for job in row["requests"]))
    return {"skipped_slots": _stats(skipped), "p95_completion_lateness_seconds": _stats(p95),
            "completed_wavs": _stats(completed)}


def _save(output: Path, record: dict) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    """Run new process launches and then the matched synthetic host trials."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python-bundle", type=Path, default=PYTHON_BUNDLE)
    parser.add_argument("--dotnet-bundle", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--baseline-dotnet-bundle", type=Path,
                        help="Measure the candidate profile matrix with a preserved Balanced baseline.")
    parser.add_argument("--baseline-phase", choices=(5, 6), type=int, default=5,
                        help="Label the preserved baseline in the report.")
    parser.add_argument("--launches", type=int, default=3)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--host-seconds", type=int, default=45)
    parser.add_argument("--host-trials", type=int, default=3, help="Trials per host condition in qualification mode.")
    parser.add_argument("--host-cpus", type=int, default=4)
    parser.add_argument("--entities", type=int, default=12_000)
    parser.add_argument("--output", type=Path, default=Path("output/benchmarks/poc-05/comparison.json"))
    args = parser.parse_args()
    if min(args.launches, args.repeats, args.host_cpus, args.entities, args.host_trials) < 1 or min(args.warmups, args.host_seconds) < 0:
        parser.error("Use positive counts and nonnegative warmup and host durations.")

    qualification = args.baseline_dotnet_bundle is not None
    bundles = {"dotnet": args.dotnet_bundle, f"poc{args.baseline_phase:02}": args.baseline_dotnet_bundle} if qualification else {
        "python": args.python_bundle, "dotnet": args.dotnet_bundle}
    manifests = {name: json.loads((path / "runtime-manifest.json").read_text())
                 for name, path in bundles.items() if name != "python"}
    result = {"timestamp": datetime.now().astimezone().isoformat(),
              "hardware": {**_topology(), "nvidia_gpus": _nvidia_gpus(), "logical_cpu_count": os.cpu_count()},
              "benchmark_python": platform.python_version(),
              "execution_provider": "CPUExecutionProvider",
              "onnxruntime": manifests["dotnet"]["nuget"]["Microsoft.ML.OnnxRuntime"]["version"],
              "model_export_revision": "1939ad2a8e416c0acfeecc08a694d14ef25f2231",
              "model_sha256": "8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb",
              "inputs": WORKLOAD, "launches": args.launches, "warmups": args.warmups, "repeats": args.repeats,
              "distributions": {name: distribution_sizes(path) for name, path in bundles.items()},
              "dotnet_manifest": manifests["dotnet"], "runtime_manifests": manifests, "trials": {}, "summary": {}}
    if not qualification:
        result["python_dependencies"] = json.loads((args.python_bundle / "runtime-packages.json").read_text())
    start = perf_counter()
    for profile in PROFILES:
        paired = profile == "balanced" or (profile == "default" and not qualification)
        names = bundles if paired else {"dotnet": args.dotnet_bundle}
        launches = args.launches if paired or qualification else 1
        rows = {name: [] for name in names}
        result["trials"][profile] = rows
        for index in range(launches):
            order = names if index % 2 == 0 else reversed(names)
            for name in order:
                bundle = names[name]
                rows[name].append(_launch(bundle, profile, args.warmups, args.repeats, qualify=qualification))
                _save(args.output, result)
        result["summary"][profile] = {name: _summarize(runs) for name, runs in rows.items()}
        print(f"Recorded {profile} trials.", flush=True)
        _save(args.output, result)
    if args.host_seconds:
        result["host_configuration"] = {"seconds": args.host_seconds, "cpus": args.host_cpus,
                                        "entities": args.entities, "trials": args.host_trials if qualification else 1}
        if qualification:
            _qualify_host(bundles, args, result)
        else:
            result["host_configuration"]["cpu_profile"] = "balanced"
            result["coexistence"] = _compare_host(bundles, args.host_seconds, args.entities, args.host_cpus)
    result["elapsed_seconds"] = perf_counter() - start
    _save(args.output, result)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
