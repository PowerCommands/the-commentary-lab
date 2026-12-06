# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Measure fresh standalone workers and repeated CPU synthesis on Windows."""

import argparse
import ctypes
import json
import platform
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

from commentary_lab.kokoro import DEFAULT_VOICE, THREADS

from .build_runtime import DEFAULT_OUTPUT
from .download_kokoro import REVISION
from .evaluate_kokoro import PASSAGES, RUNS, WARMUPS
from .expression_cases import DYNAMIC
from .runtime_client import RuntimeClient, case_request


class _MemoryCounters(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in (
            "peak_working_set", "working_set", "peak_paged_pool", "paged_pool",
            "peak_nonpaged_pool", "nonpaged_pool", "pagefile", "peak_pagefile",
            "private_usage",
        )
    ]


def process_counters(pid: int) -> dict:
    """Read Windows working set and cumulative CPU seconds for a child."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    created, exited, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD
    ]
    handle = kernel.OpenProcess(0x410, False, pid)  # Query information and read process memory.
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        memory = _MemoryCounters(ctypes.sizeof(_MemoryCounters))
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.size):
            raise ctypes.WinError(ctypes.get_last_error())
        if not kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                      ctypes.byref(kernel_time), ctypes.byref(user_time)):
            raise ctypes.WinError(ctypes.get_last_error())
        handles = wintypes.DWORD()
        if not kernel.GetProcessHandleCount(handle, ctypes.byref(handles)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)
    return {
        "working_set_bytes": memory.working_set,
        "peak_working_set_bytes": memory.peak_working_set,
        "private_bytes": memory.private_usage,
        "open_handles": handles.value,
        "cpu_seconds": sum((t.dwHighDateTime << 32) + t.dwLowDateTime
                           for t in (kernel_time, user_time)) / 1e7,
    }


def benchmark(bundle: Path) -> dict:
    """Compare the same passages and request counts used in POC 02."""
    base = {"voice": DEFAULT_VOICE}
    conditions = {"poc-01-medium": {**base, "text": PASSAGES["medium"]}}
    conditions.update({f"dynamic-{case.name}": case_request(case, DEFAULT_VOICE)
                       for case in DYNAMIC if case.name in {"single", "segmented", "combined"}})
    cases = {name: {"configuration": fields, "warmups": [], "measured": []}
             for name, fields in conditions.items()}
    with RuntimeClient(bundle) as client:
        starting, _ = client.expect("starting")
        ready, startup = client.expect("ready")
        pid = client.process.pid
        idle = process_counters(pid)
        cold, _ = client.synthesize(**base, text=PASSAGES["short"])
        after_cold = process_counters(pid)
        for index in range(WARMUPS + RUNS):
            for name, fields in conditions.items():
                result, _ = client.synthesize(**fields)
                result["process"] = process_counters(pid)
                kind = "warmups" if index < WARMUPS else "measured"
                cases[name][kind].append(result)
        final = process_counters(pid)
        shutdown = client.shutdown()

    groups = {}
    for path in bundle.rglob("*"):
        if path.is_file():
            relative = path.relative_to(bundle)
            group = relative.parts[0] if len(relative.parts) > 1 else "top_level"
            groups[group] = groups.get(group, 0) + path.stat().st_size
    return {
        "timestamp": datetime.now().astimezone().isoformat(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "runtime_python": "3.10.11",
        "packages": json.loads((bundle / "runtime-packages.json").read_text(encoding="utf-8")),
        "runtime": startup["version"],
        "provider": "CPUExecutionProvider",
        "intra_op_threads": THREADS,
        "model_revision": REVISION,
        "checksums": dict(row.split()[::-1] for row in
                          (bundle / "kokoro-sha256.txt").read_text(encoding="ascii").splitlines()),
        "distribution_bytes": groups,
        "zip_bytes": bundle.with_suffix(".zip").stat().st_size,
        "cold_process_start_seconds": starting - client.started,
        "time_to_ready_seconds": ready - client.started,
        "startup": startup,
        "cold_short": {"configuration": {**base, "text": PASSAGES["short"]}, **cold},
        "idle_process": idle,
        "after_cold_process": after_cold,
        "final_process": final,
        "shutdown_seconds": shutdown,
        "cases": cases,
    }


def main() -> int:
    """Write one raw JSON benchmark run."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = benchmark(args.bundle)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
