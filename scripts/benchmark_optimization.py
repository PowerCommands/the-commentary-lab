# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Compare Kokoro exports and ONNX Runtime CPU scheduling on Windows."""

import argparse
import ctypes
import json
import os
import platform
import subprocess
import sys
import winreg
from ctypes import wintypes
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, sleep

from commentary_lab.kokoro import DEFAULT_MODEL_DIR

from .benchmark_runtime import process_counters
from .download_kokoro import REVISION, VARIANT_MANIFEST, model_manifest
from .evaluate_kokoro import PASSAGES
from .expression_cases import DYNAMIC
from .runtime_client import RuntimeClient, case_request
from .validate_runtime import _validate_wav

BUNDLE = Path("output/distribution/commentary-lab-win-x64-poc04")
RESULTS = Path("output/benchmarks/poc-04")
REFERENCE = "model.onnx"
CPU_CASES = {
    "reference": (),
    "one": ("--intra-threads", "1", "--no-spin"),
    "two": ("--intra-threads", "2", "--no-spin"),
    "four": ("--intra-threads", "4", "--no-spin"),
    "six": ("--intra-threads", "6", "--no-spin"),
    "eight": ("--intra-threads", "8", "--no-spin"),
    "eight-spin": ("--intra-threads", "8"),
    "parallel": ("--intra-threads", "2", "--inter-threads", "2", "--execution", "parallel", "--no-spin"),
    "basic": ("--intra-threads", "4", "--graph", "basic", "--no-spin"),
    "extended": ("--intra-threads", "4", "--graph", "extended", "--no-spin"),
    "disabled": ("--intra-threads", "4", "--graph", "disabled", "--no-spin"),
}
CONDITIONS = {
    "short": {"voice": "af_heart", "text": PASSAGES["short"]},
    "long": {"voice": "am_michael", "text": PASSAGES["medium"]},
    "combined": case_request(next(case for case in DYNAMIC if case.name == "combined"), "bm_george"),
}


def model_files() -> list[str]:
    """Return all exports in the pinned model revision."""
    return [REFERENCE, *(Path(row.split()[1]).name for row in
                         VARIANT_MANIFEST.read_text(encoding="ascii").splitlines())]


def worker_args(model: str, model_dir: Path, manifest_dir: Path) -> tuple[str, ...]:
    """Select and verify one export and the shared English assets on startup."""
    manifest = manifest_dir / f"{Path(model).stem}.txt"
    manifest.write_text(model_manifest(model), encoding="ascii")
    return ("--model-dir", str(model_dir.resolve()), "--manifest", str(manifest.resolve()),
            "--model", model)


def _topology() -> dict:
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
        processor = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    memory = ctypes.c_ulonglong()
    if not kernel.GetPhysicallyInstalledSystemMemory(ctypes.byref(memory)):
        raise ctypes.WinError(ctypes.get_last_error())
    return {"processor": processor, "logical_processors": os.cpu_count(),
            "physical_memory_bytes": memory.value * 1024, "platform": platform.platform()}


def _cpu_mask(pid: int, count: int) -> int:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.GetProcessAffinityMask.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(ctypes.c_size_t)] * 2
    kernel.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    handle = kernel.OpenProcess(0x600, False, pid)  # Query and set process information.
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        process, system = ctypes.c_size_t(), ctypes.c_size_t()
        if not kernel.GetProcessAffinityMask(handle, ctypes.byref(process), ctypes.byref(system)):
            raise ctypes.WinError(ctypes.get_last_error())
        available = [1 << index for index in range(process.value.bit_length())
                     if process.value & (1 << index)]
        if count > len(available):
            raise ValueError(f"Only {len(available)} logical CPUs are available for affinity.")
        mask = sum(available[:count])
        if not kernel.SetProcessAffinityMask(handle, mask):
            raise ctypes.WinError(ctypes.get_last_error())
        return mask
    finally:
        kernel.CloseHandle(handle)


def _host_frame(entities: int) -> int:
    # Bounded deterministic integer simulation with position and velocity updates.
    position, velocity = 37, 143
    for entity in range(entities):
        velocity = (velocity + (entity & 127) - (position >> 12)) & 4095
        position = (position + velocity * 3) & 1048575
    return position


def _host_worker(frames: int, entities: int, cpus: int) -> None:
    mask = _cpu_mask(os.getpid(), cpus) if cpus else None
    print("ready", flush=True)
    sys.stdin.readline()
    before = process_counters(os.getpid())
    start = perf_counter()
    interval = 1 / 60
    rows = []
    checksum = 0
    frame = 0
    while frame < frames:
        scheduled = start + frame * interval
        sleep(max(0, scheduled - perf_counter()))
        began = perf_counter()
        checksum += _host_frame(entities)
        finished = perf_counter()
        skipped = min(frames - frame - 1, int((finished - scheduled) / interval))
        rows.append({"scheduled_seconds": scheduled, "compute_seconds": finished - began,
                     "start_lateness_seconds": began - scheduled,
                     "completion_lateness_seconds": finished - scheduled, "skipped": skipped})
        frame += 1 + skipped
    print(json.dumps({"frame_interval_seconds": interval, "entities": entities,
                      "planned_frames": frames, "checksum": checksum, "frames": rows,
                      "affinity_mask": mask,
                      "first_frame_seconds": start, "finished_seconds": finished,
                      "process_before": before, "process_after": process_counters(os.getpid())}))


def _host_trial(client: RuntimeClient | None, seconds: int, cpus: int, entities: int) -> dict:
    command = [sys.executable, "-B", "-m", "scripts.benchmark_optimization",
               "host-worker", "--host-seconds", str(seconds), "--entities", str(entities),
               "--host-cpus", str(cpus)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as host:
        try:
            if host.stdout.readline().strip() != "ready":
                raise ValueError("Synthetic host failed to initialize.")
            host.stdin.write("\n")
            host.stdin.flush()
            started = perf_counter()
            rows = []
            while client and perf_counter() - started < seconds:
                # Alternate work continuously. Retain the interval of every overlap.
                name = ("short", "long", "combined")[len(rows) % 3]
                rows.append(_measure(client, name))
            report, _ = host.communicate(timeout=seconds + 15)
            if host.returncode:
                raise ValueError(f"Synthetic host exited with {host.returncode}.")
        finally:
            if host.poll() is None:
                host.kill()
                host.wait()
    return {**json.loads(report), "requests": rows}


def _measure(client: RuntimeClient, condition: str) -> dict:
    pid = client.process.pid
    before = process_counters(pid)
    started = perf_counter()
    result, wav = client.synthesize(**CONDITIONS[condition])
    after = process_counters(pid)
    cpu = after["cpu_seconds"] - before["cpu_seconds"]
    if _validate_wav(wav) != result["audio_seconds"]:
        raise ValueError("The WAV duration differs from the protocol metadata.")
    return {**result, "condition": condition, "starts_at_seconds": started,
            "audio_bytes": len(wav), "process": after, "process_cpu_seconds": cpu,
            "logical_cpu_equivalents": cpu / result["playable_seconds"],
            "realtime_factor": result["playable_seconds"] / result["audio_seconds"]}


def _trial(bundle: Path, arguments: tuple[str, ...], repeats: int, warmups: int,
           host_seconds: int, cpus: int, entities: int, timeout: int) -> dict:
    with RuntimeClient(bundle, arguments=arguments, response_timeout=timeout) as client:
        pid = client.process.pid
        if host_seconds and cpus:
            _cpu_mask(pid, cpus)
        starting, _ = client.expect("starting")
        started = process_counters(pid)
        try:
            received, message = client.receive()
        except TimeoutError as error:
            client.process.kill()
            client.process.wait(timeout=20)
            return {"error": f"Readiness timeout: {error}", "diagnostics": client.diagnostics()}
        if message["event"] != "ready":
            client.process.wait(timeout=20)
            return {"error": message, "diagnostics": client.diagnostics()}
        ready = process_counters(pid)
        first = _measure(client, "short")
        warm = [_measure(client, name) for _ in range(warmups) for name in CONDITIONS]
        measured = [_measure(client, name) for _ in range(repeats) for name in CONDITIONS]
        coexistence = _host_trial(client, host_seconds, cpus, entities) if host_seconds else None
        active_end = process_counters(pid)
        idle_start = perf_counter()
        sleep(1)
        idle_end = process_counters(pid)
        idle_seconds = perf_counter() - idle_start
        shutdown = client.shutdown()
        return {"starts_in_seconds": starting - client.started,
                "ready_in_seconds": received - client.started, "ready": message,
                "starting_process": started, "ready_process": ready, "first_short": first,
                "warmups": warm, "measured": measured, "coexistence": coexistence,
                "active_end_process": active_end, "idle_end_process": idle_end,
                "idle_seconds": idle_seconds, "shutdown_seconds": shutdown,
                "diagnostics": client.diagnostics()}


def distribution_sizes(bundle: Path) -> dict:
    """Read extracted and compressed file inventories from an assembled package."""
    from zipfile import ZipFile

    def group(name: str) -> str:
        parts = name.split("/")
        if len(parts) == 1:
            return "root"
        if parts[0] == "packages":
            return "/".join(parts[:2])
        return "/".join(parts[:2]) if parts[0] == "models" else parts[0]

    sizes: dict[str, dict] = {}
    zip_path = bundle.with_name(bundle.name + ".zip")
    with ZipFile(zip_path) as archive:
        for item in archive.infolist():
            row = sizes.setdefault(group(item.filename), {"extracted": 0, "compressed_members": 0})
            row["extracted"] += (bundle / item.filename).stat().st_size
            row["compressed_members"] += item.compress_size
    return {"zip_bytes": zip_path.stat().st_size,
            "extracted_bytes": sum(row["extracted"] for row in sizes.values()), "groups": sizes}


def main() -> int:
    """Save raw results after each independent trial."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("models", "cpu", "host", "host-worker"))
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--model", choices=model_files(), action="append")
    parser.add_argument("--cpu", choices=CPU_CASES, action="append")
    parser.add_argument("--launches", type=int, default=3)
    parser.add_argument("--repeats", type=int, default=8)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--timeout-seconds", type=int, default=45)
    parser.add_argument("--host-seconds", type=int, default=12)
    parser.add_argument("--host-cpus", type=int, default=4, help="Zero leaves affinity unrestricted.")
    parser.add_argument("--entities", type=int, default=12000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if min(args.launches, args.repeats, args.host_seconds, args.entities, args.timeout_seconds) < 1:
        parser.error("Launches, repeats, host seconds, entities and timeouts must be positive.")
    if args.warmups < 0 or args.host_cpus < 0:
        parser.error("Warmups and host CPUs must be nonnegative.")
    if args.mode == "host-worker":
        _host_worker(args.host_seconds * 60, args.entities, args.host_cpus)
        return 0
    output = args.output or RESULTS / f"{args.mode}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    hosts = args.host_seconds if args.mode == "host" else 0
    cases = args.cpu or (["reference"] if args.mode == "models" else list(CPU_CASES))
    models = args.model or (model_files() if args.mode == "models" else [REFERENCE])
    result = {"timestamp": datetime.now().astimezone().isoformat(), **_topology(),
              "private_python": subprocess.check_output(
                  [str(args.bundle / "python/python.exe"), "--version"], text=True).strip(),
              "packages": json.loads((args.bundle / "runtime-packages.json").read_text(encoding="utf-8")),
              "model_revision": REVISION, "provider": "CPUExecutionProvider",
              "conditions": CONDITIONS, "distribution": distribution_sizes(args.bundle),
              "launches": args.launches, "repeats": args.repeats, "warmups": args.warmups,
              "response_timeout_seconds": args.timeout_seconds,
              "host_seconds": hosts, "host_cpus": args.host_cpus, "host_baseline": [], "trials": []}
    with TemporaryDirectory(dir=output.parent) as temp:
        for launch in range(args.launches):
            if hosts:
                result["host_baseline"].append(_host_trial(None, hosts, args.host_cpus, args.entities))
            # Reverse the order on alternate passes to reduce systematic time/order effects.
            scenarios = [(model, case) for model in models for case in cases]
            for model, case in scenarios if launch % 2 == 0 else reversed(scenarios):
                manifest = worker_args(model, args.model_dir, Path(temp))
                trial = {"launch": launch, "model": model, "cpu_case": case,
                         "flags": CPU_CASES[case], "sha256": model_manifest(model).split()[0],
                         "model_bytes": (args.model_dir / "onnx" / model).stat().st_size}
                try:
                    trial.update(_trial(args.bundle, manifest + CPU_CASES[case], args.repeats,
                                        args.warmups, hosts, args.host_cpus, args.entities,
                                        args.timeout_seconds))
                except (TimeoutError, ValueError) as error:
                    trial["error"] = str(error)
                result["trials"].append(trial)
                print(f"{model} {case} launch {launch + 1}: "
                      f"{trial.get('error', 'completed')}", flush=True)
                output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
