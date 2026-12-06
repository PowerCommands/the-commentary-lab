# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Serve a single host over UTF-8 JSON Lines using one background synthesizer."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import logging
import os
import re
import sys
from collections import deque
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from threading import Condition, Event, Thread
from time import perf_counter
from typing import BinaryIO

from .expression import PROFILES
from .kokoro import (
    CpuExecution, DEFAULT_MODEL_DIR, GRAPH_LEVELS, MODEL_NAME, SAMPLE_RATE, Kokoro, list_voices,
)
from .runtime import Cancelled, SynthesisRequest, synthesize

PROTOCOL_VERSION = 1
RUNTIME_VERSION = "0.1.0.dev0"
MAX_LINE = 64 * 1024
QUEUE_CAPACITY = 4
CPU_PROFILES = {
    "low-impact": CpuExecution(intra_threads=1, spin=False),
    "balanced": CpuExecution(intra_threads=2, spin=False),
    "performance": CpuExecution(spin=False),
}
REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
log = logging.getLogger(__name__)


def verify_assets(root: Path, manifest: Path) -> list[Path]:
    """Verify every relative path and SHA-256 in a local manifest."""
    assets = []
    for row in manifest.read_text(encoding="utf-8").splitlines():
        expected, asset = row.split(maxsplit=1)
        relative = PurePosixPath(asset)
        if relative.is_absolute() or ".." in relative.parts or ":" in asset or "\\" in asset:
            raise ValueError("Invalid asset path in the SHA-256 manifest.")
        path = root / relative
        if not path.is_file():
            raise ValueError(f"Missing asset {asset}.")
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch for {asset}.")
        assets.append(Path(relative))
    if not assets:
        raise ValueError("The SHA-256 manifest has no assets.")
    return assets


def verified_voices(root: Path, manifest: Path, model: str) -> list[str]:
    """Require the selected graph, the tokenizer and at least one verified voice."""
    assets = set(verify_assets(root, manifest))
    if not {Path("onnx") / model, Path("tokenizer.json")} <= assets:
        raise ValueError("The manifest must cover the selected model and tokenizer.")
    voices = [voice for voice in list_voices(root) if Path(f"voices/{voice}.bin") in assets]
    if not voices:
        raise ValueError("The manifest must cover at least one installed English voice.")
    return voices


def _send(output: BinaryIO, event: str, request_id: str | None, **fields: object) -> None:
    line = {"event": event, "id": request_id, **fields}
    output.write(json.dumps(line, ensure_ascii=True).encode("ascii") + b"\n")
    output.flush()


@dataclass
class _Job:
    request_id: str
    settings: SynthesisRequest
    cancelled: Event = field(default_factory=Event)


class Worker:
    """Coordinate a FIFO queue and serialize replies from the reader and synthesizer."""

    def __init__(self, engine: Kokoro, voices: list[str], output: BinaryIO) -> None:
        self.engine = engine
        self.voices = voices
        self.output = output
        self.state = Condition()
        self.pending: deque[_Job] = deque()
        self.active: _Job | None = None
        self.closing = False

    def send(self, event: str, request_id: str | None = None, **fields: object) -> None:
        """Publish one reply while the caller owns the state lock or startup is single-threaded."""
        _send(self.output, event, request_id, **fields)

    def error(self, request_id: str | None, code: str, message: str) -> None:
        """Publish a structured error without attaching input text or a traceback."""
        self.send("error", request_id, code=code, message=message)

    def _render_queue(self) -> None:
        while True:
            with self.state:
                self.state.wait_for(lambda: self.pending or self.closing)
                if not self.pending:
                    return
                job = self.pending.popleft()
                self.active = job
            result = None
            audio = None
            error = None
            try:
                result = synthesize(self.engine, job.settings, job.cancelled)
                audio = base64.b64encode(result.wav).decode("ascii")
            except Cancelled:
                pass
            except ValueError:
                error = ("invalid_text", "The speech text could not be phonemized.")
            except Exception as failure:
                log.error("Synthesis failed (%s).", type(failure).__name__)
                error = ("synthesis_failed", "The local engine could not synthesize this request.")
            with self.state:
                try:
                    if job.cancelled.is_set():
                        self.send("cancelled", job.request_id)
                    elif error is not None:
                        self.error(job.request_id, *error)
                    else:
                        self.send("completed", job.request_id, wav_base64=audio, **result.metadata)
                except OSError:
                    self.pending.clear()
                    self.closing = True
                    return
                finally:
                    self.active = None
                    # The next queue wait may be long. Release the previous response buffers.
                    del result, audio

    def _cancel(self, request_id: str, target: object) -> None:
        for job in self.pending:
            if target == job.request_id:
                self.pending.remove(job)
                self.send("cancelling", request_id, target=target, state="queued")
                self.send("cancelled", job.request_id)
                return
        if self.active is not None and target == self.active.request_id:
            self.active.cancelled.set()
            self.send("cancelling", request_id, target=target, state="active")
        else:
            self.error(request_id, "not_pending", "There is no queued or active request for target.")

    def _dispatch(self, message: dict) -> str | None:
        request_id = message.pop("id", None)
        command = message.pop("op", None)
        if not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id):
            self.error(None, "invalid_request", "Provide a valid request id.")
            return None
        if ((self.active is not None and self.active.request_id == request_id)
                or any(job.request_id == request_id for job in self.pending)):
            self.error(None, "duplicate_id", "Request id is already active or queued.")
            return None
        if command == "synthesize":
            if len(self.pending) >= QUEUE_CAPACITY:
                self.error(request_id, "queue_full", "The synthesis queue is full. Retry later.")
                return None
            try:
                settings = SynthesisRequest.parse(message, self.voices)
            except ValueError as error:
                self.error(request_id, "invalid_request", str(error))
                return None
            self.pending.append(_Job(request_id, settings))
            self.send("accepted", request_id)
            self.state.notify()
        elif command == "cancel" and message.keys() == {"target"}:
            self._cancel(request_id, message["target"])
        elif command == "health" and not message:
            self.send("health", request_id, ready=True, queued=len(self.pending),
                      active=self.active is not None, queue_capacity=QUEUE_CAPACITY,
                      version=RUNTIME_VERSION, protocol=PROTOCOL_VERSION)
        elif command == "voices" and not message:
            self.send("voices", request_id, voices=self.voices, profiles=list(PROFILES))
        elif command == "shutdown" and not message:
            self.send("shutting_down", request_id)
            return request_id
        else:
            self.error(request_id, "invalid_request", "Unsupported operation or fields.")
        return None

    def serve(self, source: BinaryIO) -> None:
        """Keep reading control requests during synthesis and drain work on shutdown or EOF."""
        request_id = None
        renderer = Thread(target=self._render_queue, name="synthesis")
        renderer.start()
        try:
            while line := source.readline(MAX_LINE + 1):
                if len(line) > MAX_LINE:
                    while line and not line.endswith(b"\n"):
                        line = source.readline(MAX_LINE + 1)
                    with self.state:
                        self.error(None, "line_too_large", "Request line exceeds 64 KiB.")
                    continue
                try:
                    message = json.loads(line.decode("utf-8"))
                    if not isinstance(message, dict):
                        raise ValueError
                except (ValueError, RecursionError):
                    with self.state:
                        self.error(None, "invalid_json", "Expected one UTF-8 JSON object.")
                    continue
                with self.state:
                    request_id = self._dispatch(message)
                if request_id is not None:
                    break
        finally:
            with self.state:
                self.closing = True
                self.state.notify()
            renderer.join()
        if request_id is not None:
            self.send("stopped", request_id)


def main(distribution: Path | None = None) -> int:
    """Initialize local assets, then run the worker until the host disconnects."""
    parser = argparse.ArgumentParser(description=__doc__)
    default_model = distribution / "models" if distribution else DEFAULT_MODEL_DIR
    default_manifest = (distribution / "kokoro-sha256.txt" if distribution else
                        Path("scripts/kokoro-sha256.txt"))
    default_model_file = distribution / "runtime-model.txt" if distribution else None
    model_name = (default_model_file.read_text(encoding="ascii").strip()
                  if default_model_file and default_model_file.is_file() else "model.onnx")
    parser.add_argument("--model-dir", type=Path, default=default_model)
    parser.add_argument("--manifest", type=Path, default=default_manifest)
    parser.add_argument("--model", default=model_name, help="ONNX filename in the verified model directory.")
    parser.add_argument("--cpu-profile", choices=CPU_PROFILES,
                        help="Set a CPU scheduling preset. Individual options override it.")
    parser.add_argument("--intra-threads", type=int)
    parser.add_argument("--inter-threads", type=int)
    parser.add_argument("--execution", choices=("sequential", "parallel"))
    parser.add_argument("--graph", choices=GRAPH_LEVELS)
    parser.add_argument("--spin", action=argparse.BooleanOptionalAction)
    args = parser.parse_args()
    if not MODEL_NAME.fullmatch(args.model):
        parser.error("--model must be model.onnx or a Kokoro model-prefixed ONNX filename.")
    cpu = CPU_PROFILES[args.cpu_profile] if args.cpu_profile else CpuExecution()
    overrides = {
        "intra_threads": args.intra_threads,
        "inter_threads": args.inter_threads,
        "parallel": args.execution == "parallel" if args.execution else None,
        "graph": args.graph,
        "spin": args.spin,
    }
    try:
        cpu = replace(cpu, **{key: value for key, value in overrides.items() if value is not None})
    except ValueError as error:
        parser.error(str(error))
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

    # Keep provider output away from the protocol even if a library prints to stdout.
    sys.stdout.flush()
    with os.fdopen(os.dup(sys.stdout.fileno()), "wb") as output:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        sys.dont_write_bytecode = True
        started = perf_counter()
        try:
            _send(output, "starting", None, version=RUNTIME_VERSION, protocol=PROTOCOL_VERSION)
            try:
                voices = verified_voices(args.model_dir, args.manifest, args.model)
            except (OSError, ValueError) as error:
                log.error("Asset verification failed: %s", error)
                _send(output, "error", None, code="asset_verification_failed",
                      message="A required model asset or checksum manifest failed verification.")
                return 1
            verified = perf_counter()
            try:
                engine = Kokoro(args.model_dir, "cpu", model_name=args.model, cpu=cpu)
                loaded = perf_counter()
                for accent in ("a", "b"):
                    voice = next((name for name in voices if name.startswith(accent)), None)
                    if voice is not None:
                        engine.phonemize("Ready.", voice)
            except Exception as error:
                log.error("Runtime initialization failed (%s): %s", type(error).__name__, error)
                _send(output, "error", None, code="initialization_failed",
                      message="Check the installed engine, English resources and native libraries.")
                return 1
            worker = Worker(engine, voices, output)
            worker.send("ready", version=RUNTIME_VERSION, protocol=PROTOCOL_VERSION,
                        sample_rate=SAMPLE_RATE, queue_capacity=QUEUE_CAPACITY,
                        asset_verification_seconds=verified - started,
                        model_load_seconds=loaded - verified,
                        language_init_seconds=perf_counter() - loaded)
            worker.serve(sys.stdin.buffer)
        except BrokenPipeError:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
