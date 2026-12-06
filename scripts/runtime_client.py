# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Drive the standalone worker from local validation and measurement scripts."""

import base64
import json
import os
import subprocess
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryFile
from threading import Thread
from time import perf_counter

from .expression_cases import Case

AUDIT_BOOTSTRAP = """
import atexit
import ctypes
import runpy
import sys
from pathlib import Path

def deny_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname",
                 "socket.gethostbyaddr", "socket.sendto"}:
        raise RuntimeError("Unexpected network operation: " + event)

root = Path(sys.executable).resolve().parent.parent
if not sys.flags.isolated or any(not Path(p).resolve().is_relative_to(root) for p in sys.path):
    raise RuntimeError("Standalone sys.path is not isolated.")
sys.addaudithook(deny_network)

def check_native_paths():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetModuleHandleW.restype = ctypes.c_void_p
    kernel.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
    kernel.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint]
    path = ctypes.create_unicode_buffer(32768)
    for dll in ("python310.dll", "msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        handle = kernel.GetModuleHandleW(dll)
        if not handle or not kernel.GetModuleFileNameW(handle, path, len(path)):
            continue
        bundled = Path(path.value).resolve().is_relative_to(root)
        print("Loaded " + dll + " app-local=" + str(bundled), file=sys.stderr)

atexit.register(check_native_paths)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def case_request(case: Case, voice: str, *, phonemes: bool = False) -> dict:
    """Translate a tracked expression case into synthesis request fields."""
    return {
        "voice": voice,
        "profile": case.name if case.group == "profiles" else "neutral",
        "speed": case.profile.speed,
        "fade_ms": case.profile.fade_ms,
        "segments": [
            {"text": part.text, "speed": part.speed, "pause_after_ms": part.pause_after_ms}
            for part in case.segments
        ],
        "include_phonemes": phonemes,
    }


class RuntimeClient:
    """Own a worker process and read timed responses with a finite deadline."""

    def __init__(
        self, bundle: Path, *, cwd: Path | None = None, isolated: bool = False,
        arguments: tuple[str, ...] = (), response_timeout: float = 120,
    ) -> None:
        root = bundle.resolve()
        native = root / "CommentaryWorker.exe"
        use_native = native.is_file()
        if use_native:
            command = [str(native), *arguments]
        else:
            command = [str(root / "python/python.exe"), "-B"]
            if isolated:
                command.extend(("-c", AUDIT_BOOTSTRAP))
            command.extend((str(root / "worker.py"), *arguments))
        environment = None
        if isolated:
            system = Path(os.environ["SystemRoot"])
            environment = {
                "SystemRoot": str(system), "WINDIR": str(system), "PATH": str(system / "System32"),
                "TEMP": str(cwd), "TMP": str(cwd),
            }
            if use_native:
                environment.update(DOTNET_ROOT=str(cwd), DOTNET_ROOT_X64=str(cwd),
                                   DOTNET_MULTILEVEL_LOOKUP="0")
        self.errors = TemporaryFile(mode="w+b")
        self.started = perf_counter()
        try:
            self.process = subprocess.Popen(
                command, cwd=cwd, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=self.errors,
            )
        except OSError:
            self.errors.close()
            raise
        self.messages: Queue = Queue()
        self.response_timeout = response_timeout
        self.reader = Thread(target=self._read, name="runtime-responses", daemon=True)
        self.reader.start()
        self.index = 0

    def _read(self) -> None:
        for line in self.process.stdout:
            self.messages.put((perf_counter(), line))
        self.messages.put((perf_counter(), b""))

    def __enter__(self) -> "RuntimeClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.process.stdin.close()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.reader.join(timeout=5)
        self.process.stdout.close()
        self.errors.close()

    def diagnostics(self) -> str:
        """Return the separate diagnostic stream after the worker exits."""
        self.errors.seek(0)
        return self.errors.read().decode("utf-8", errors="replace")

    def send(self, operation: str, **fields: object) -> str:
        """Send a command with a process-unique ID."""
        self.index += 1
        request_id = str(self.index)
        self.send_raw(json.dumps({"id": request_id, "op": operation, **fields}).encode() + b"\n")
        return request_id

    def send_raw(self, payload: bytes) -> None:
        """Send bytes while testing the protocol framing."""
        self.process.stdin.write(payload)
        self.process.stdin.flush()

    def receive(self) -> tuple[float, dict]:
        """Return receipt time and the next decoded message."""
        try:
            received, line = self.messages.get(timeout=self.response_timeout)
        except Empty as error:
            raise TimeoutError(
                f"No worker response within {self.response_timeout:g} seconds."
            ) from error
        if not line:
            self.process.wait(timeout=5)
            raise ValueError(f"Worker exited with status {self.process.returncode}.\n"
                             f"{self.diagnostics()}")
        return received, json.loads(line)

    def expect(self, event: str, request_id: str | None = None) -> tuple[float, dict]:
        """Check the next response's event and matching request ID."""
        time, reply = self.receive()
        if (reply["event"], reply["id"]) != (event, request_id):
            details = {key: value for key, value in reply.items() if key != "wav_base64"}
            raise ValueError(f"Expected {event} for {request_id}, got {details}.")
        return time, reply

    def synthesize(self, **fields: object) -> tuple[dict, bytes]:
        """Send one request and return timings, metadata, and the decoded WAV."""
        started = perf_counter()
        request_id = self.send("synthesize", **fields)
        accepted, _ = self.expect("accepted", request_id)
        received, reply = self.expect("completed", request_id)
        wav = base64.b64decode(reply.pop("wav_base64"), validate=True)
        reply["accepted_seconds"] = accepted - started
        reply["response_seconds"] = received - started
        reply["playable_seconds"] = perf_counter() - started
        return reply, wav

    def shutdown(self) -> float:
        """Drain the worker and return the time until a successful process exit."""
        started = perf_counter()
        request_id = self.send("shutdown")
        self.expect("shutting_down", request_id)
        self.expect("stopped", request_id)
        if self.process.wait(timeout=20):
            raise ValueError(f"Worker exit status was {self.process.returncode}.")
        return perf_counter() - started
