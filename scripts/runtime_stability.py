# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Exercise a persistent standalone worker and record queue and process behavior."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from time import perf_counter, sleep

from .benchmark_runtime import process_counters
from .build_runtime import DEFAULT_OUTPUT
from .evaluate_kokoro import PASSAGES
from .runtime_client import RuntimeClient
from .runtime_regression import VOICES
from .validate_runtime import _validate_wav


def _queued_controls(client: RuntimeClient) -> dict:
    long = client.send("synthesize", voice=VOICES[0], text=PASSAGES["long"])
    client.expect("accepted", long)
    started = perf_counter()
    while True:
        health_started = perf_counter()
        health_received, health = client.expect("health", client.send("health"))
        if health["active"]:
            break
        if perf_counter() - started > 5:
            raise ValueError("The long request did not reach active state.")

    speech = {"voice": VOICES[1], "text": PASSAGES["short"]}
    queued = [client.send("synthesize", **speech) for _ in range(4)]
    overflow = client.send("synthesize", **speech)
    queued_sent = perf_counter()
    cancel_queued = client.send("cancel", target=queued[-1])
    active_sent = perf_counter()
    cancel_active = client.send("cancel", target=long)
    for request in queued:
        client.expect("accepted", request)
    _, error = client.expect("error", overflow)
    queued_ack, pending = client.expect("cancelling", cancel_queued)
    queued_done, _ = client.expect("cancelled", queued[-1])
    active_ack, active = client.expect("cancelling", cancel_active)
    cancelled, _ = client.expect("cancelled", long)
    if (error["code"], pending["state"], active["state"]) != ("queue_full", "queued", "active"):
        raise ValueError("The worker did not report queue backpressure and both cancellation states.")
    for request in queued[:-1]:
        client.expect("completed", request)
    return {"health_seconds": health_received - health_started,
            "controls_seconds": perf_counter() - started, "cancelled_at_seconds": cancelled - started,
            "queued_ack_seconds": queued_ack - queued_sent, "queued_terminal_seconds": queued_done - queued_sent,
            "active_ack_seconds": active_ack - active_sent, "active_terminal_seconds": cancelled - active_sent,
            "completed_fifo": 3,
            "queue_full": 1, "cancelled_queued": 1, "cancelled_active": 1}


def _save(output: Path, record: dict) -> None:
    temporary = output.with_suffix(".part")
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)


def soak(bundle: Path, output: Path, seconds: int, requests: int, arguments: list[str],
         *, mixed: bool = False, memory: bool = False) -> None:
    """Run paced work, write checkpoints, and record a validated shutdown."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with RuntimeClient(bundle, arguments=tuple(arguments)) as client:
        client.expect("starting")
        _, ready = client.expect("ready")
        started = perf_counter()
        pid = client.process.pid
        record = {"timestamp": datetime.now().astimezone().isoformat(), "worker_pid": pid,
                  "target_seconds": seconds, "target_requests": requests,
                  "worker_arguments": arguments, "ready": ready, "requests": [], "mixed": mixed,
                  "controls": [], "snapshots": [], "completed": False, "failures": []}

        def snapshot(phase: str) -> None:
            sample = {"phase": phase, "elapsed_seconds": perf_counter() - started, **process_counters(pid)}
            if memory:
                _, health = client.expect("health", client.send("health"))
                sample.update(health["memory"])
            record["snapshots"].append(sample)

        try:
            snapshot("ready")
            voices = VOICES
            if mixed:
                _, available = client.expect("voices", client.send("voices"))
                voices = available["voices"]
            invalid = client.send("synthesize", voice=VOICES[0], text="!!!")
            client.expect("accepted", invalid)
            _, error = client.expect("error", invalid)
            if error["code"] != "invalid_text":
                raise ValueError("The invalid text request did not report invalid_text.")
            record["invalid_text_recovery"] = True
            for index in range(requests):
                # Pace bursts over the full interval and leave idle time between bursts.
                if index % 10 == 0:
                    sleep(max(0, started + index * seconds / requests - perf_counter()))
                    snapshot("before_burst")
                    _save(output, record)
                if index % 100 == 0:
                    record["controls"].append({"request": index, **_queued_controls(client)})
                case = "long" if index % 7 == 0 else "medium" if mixed and index % 5 == 0 else "short"
                before = process_counters(pid)
                try:
                    result, wav = client.synthesize(text=PASSAGES[case],
                                                    voice=voices[index % len(voices)])
                    if _validate_wav(wav) != result["audio_seconds"]:
                        raise ValueError("WAV duration disagrees with worker metadata.")
                except (TimeoutError, ValueError) as error:
                    record["failures"].append({"request": index, "case": case, "error": str(error)})
                    raise
                after = process_counters(pid)
                record["requests"].append({"case": case, "elapsed_seconds": perf_counter() - started,
                                           "worker_cpu_seconds": after["cpu_seconds"] - before["cpu_seconds"],
                                           **result})
                if index % 10 == 9 or index == requests - 1:
                    snapshot("after_burst")
                    _save(output, record)
            sleep(max(0, started + seconds - perf_counter()))
            snapshot("final_idle")
            record["shutdown_seconds"] = client.shutdown()
            record["completed"] = True
        except Exception as error:
            if not record["failures"]:
                record["failures"].append({"error": str(error)})
            raise
        finally:
            record["elapsed_seconds"] = perf_counter() - started
            _save(output, record)


def main() -> int:
    """Measure sustained operation and preserve progress if a validation fails."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=1800)
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--worker-arg", action="append", default=[])
    parser.add_argument("--mixed", action="store_true", help="Include medium requests and cycle all installed voices.")
    parser.add_argument("--memory", action="store_true", help="Sample managed memory from a POC 07 worker.")
    args = parser.parse_args()
    if args.seconds < 1 or args.requests < 1:
        parser.error("--seconds and --requests must be positive.")
    if args.memory:
        args.worker_arg.append("--memory-diagnostics")
    soak(args.bundle, args.output, args.seconds, args.requests, args.worker_arg, mixed=args.mixed, memory=args.memory)
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
