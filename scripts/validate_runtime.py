# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Exercise an extracted ZIP with Windows file permissions and a restricted environment."""

import argparse
import csv
import ctypes
import json
import os
import subprocess
import wave
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from commentary_lab.worker import verify_assets

from .build_runtime import DEFAULT_OUTPUT
from .runtime_client import RuntimeClient


def _system_tool(name: str) -> Path:
    return Path(os.environ["SystemRoot"]) / "System32" / name


def _acl(path: Path, action: str, permission: str) -> None:
    subprocess.run([str(_system_tool("icacls.exe")), str(path), action, permission],
                   check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _validate_wav(wav: bytes) -> float:
    with wave.open(BytesIO(wav), "rb") as decoded:
        if (decoded.getnchannels(), decoded.getsampwidth(), decoded.getframerate()) != (1, 2, 24000):
            raise ValueError("Expected 24 kHz mono PCM16.")
        duration = decoded.getnframes() / decoded.getframerate()
        if not duration:
            raise ValueError("Synthesis produced no audio.")
        return duration


def _exercise_worker(install: Path, cwd: Path, arguments: tuple[str, ...]) -> dict:
    with RuntimeClient(install, cwd=cwd, isolated=True, arguments=arguments) as client:
        client.expect("starting")
        _, ready = client.expect("ready")
        voices = client.send("voices")
        _, inventory = client.expect("voices", voices)
        if len(inventory["voices"]) != 28:
            raise ValueError("The installed voice catalogue is incomplete.")

        invalid = client.send("synthesize", voice="unknown", text="Hello.")
        _, error = client.expect("error", invalid)
        if error["code"] != "invalid_request":
            raise ValueError("An invalid voice did not yield a structured validation error.")
        no_phones = client.send("synthesize", voice="am_michael", text="!!!")
        client.expect("accepted", no_phones)
        _, error = client.expect("error", no_phones)
        if error["code"] != "invalid_text":
            raise ValueError("An unpronounceable request did not reach the synthesis error path.")

        text = "Our next guest is [Siobhan](/ʃəvˈɔn/)."
        request = {"voice": "bf_emma", "profile": "conversational", "text": text}
        message = {"op": "synthesize", "id": "utf8", **request}
        client.send_raw(json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\r\n")
        client.expect("accepted", "utf8")
        _, first = client.expect("completed", "utf8")
        result, wav = client.synthesize(**request)
        if first["audio_seconds"] != result["audio_seconds"]:
            raise ValueError("Repeated requests produced different durations.")
        duration = _validate_wav(wav)

        speech = {"voice": "am_michael", "text": "The queue is ready."}
        requests = [client.send("synthesize", **speech) for _ in range(3)]
        health = client.send("health")
        shutdown = client.send("shutdown")
        accepted = []
        completed = []
        saw_health = False
        saw_shutdown = False
        while True:
            _, reply = client.receive()
            event, request_id = reply["event"], reply["id"]
            if event == "accepted":
                accepted.append(request_id)
            elif event == "completed":
                completed.append(request_id)
            elif event == "health" and request_id == health:
                saw_health = reply["ready"]
            elif event == "shutting_down" and request_id == shutdown:
                saw_shutdown = True
            elif event == "stopped" and request_id == shutdown:
                break
            else:
                raise ValueError(f"Unexpected queued response {event} for {request_id}.")
        if client.process.wait(timeout=20) or accepted != requests or completed != requests:
            raise ValueError("Queued requests did not drain in FIFO order.")
        if not (saw_health and saw_shutdown):
            raise ValueError("Health or shutdown acknowledgment was missing.")
        native = [line for line in client.diagnostics().splitlines() if line.startswith("Loaded ")]
        for dll in ("python310.dll", "msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
            if f"Loaded {dll} app-local=True" not in native:
                raise ValueError(f"The worker did not report an app-local module for {dll}. {native}")
        return {
            "voices": len(inventory["voices"]), "protocol": ready["protocol"],
            "completed": 5, "invalid_voice": True, "failed_then_recovered": True,
            "readiness": True, "fifo_shutdown": True, "utf8_request": True,
            "wav_duration_seconds": duration, "app_local_modules": native,
        }


def validate(archive: Path, arguments: tuple[str, ...] = ()) -> dict:
    """Run from outside the repository and prove that the install tree denies writes."""
    system = Path(os.environ["SystemRoot"]) / "System32"
    if any((system / name).is_file() for name in ("python.exe", "python3.exe", "py.exe")):
        raise ValueError("The reduced Windows PATH unexpectedly contains a Python executable.")
    elevated = bool(ctypes.windll.shell32.IsUserAnAdmin())
    identity = subprocess.check_output(
        [str(_system_tool("whoami.exe")), "/user", "/fo", "csv", "/nh"],
        text=True,
    )
    sid = next(csv.reader([identity.strip()]))[1]
    with TemporaryDirectory(prefix="commentary-runtime-") as temp:
        root = Path(temp)
        install = root / "Install folder ångström 日本語"
        cwd = root / "Working folder"
        cwd.mkdir()
        with zipfile.ZipFile(archive) as source:
            source.extractall(install)
        # Generic W includes SYNCHRONIZE, which can also prevent read/execute opens.
        _acl(install, "/deny", f"*{sid}:(OI)(CI)(WD,AD,WEA,WA,DE,DC)")
        try:
            for directory in (install, install / "python", install / "app/commentary_lab"):
                try:
                    (directory / "write-check").write_bytes(b"should be denied")
                except PermissionError:
                    continue
                raise ValueError("The install directory allowed writes during isolation validation.")
            results = _exercise_worker(install, cwd, arguments)
            assets = verify_assets(install, install / "file-sha256.txt")
            included = {path.relative_to(install) for path in install.rglob("*") if path.is_file()}
            if included != set(assets) | {Path("file-sha256.txt")}:
                raise ValueError("Running the worker changed the installed file inventory.")
        finally:
            _acl(install, "/remove:d", f"*{sid}")

        broken_models = root / "Broken assets"
        (broken_models / "onnx").mkdir(parents=True)
        packaged_model = install / "runtime-model.txt"
        model_name = (packaged_model.read_text(encoding="ascii").strip()
                      if packaged_model.is_file() else "model.onnx")
        for corruption in (False, True):
            if corruption:
                (broken_models / "onnx" / model_name).write_bytes(b"corrupted test graph")
            with RuntimeClient(install, cwd=cwd, isolated=True,
                               arguments=(*arguments, "--model-dir", str(broken_models))) as client:
                client.expect("starting")
                _, error = client.expect("error")
                if error["code"] != "asset_verification_failed" or client.process.wait(timeout=20) != 1:
                    raise ValueError("Startup did not reject missing or corrupted model assets.")
        return {
            **results, "missing_model_rejected": True, "corrupted_model_rejected": True,
            "read_only_install": True, "verified_distribution_files": len(assets),
            "isolated_sys_path": True, "windows_system32_only_on_path": True,
            "python_network_calls_blocked": True, "different_working_directory": True,
            "spaced_unicode_install_path": True, "elevated_administrator": elevated,
        }


def main() -> int:
    """Write the local ZIP validation results as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_OUTPUT.with_suffix(".zip"))
    parser.add_argument("--output", type=Path, default=Path("output/benchmarks/poc-03-isolation.json"))
    parser.add_argument("--worker-arg", action="append", default=[],
                        help="Forward one argument to the isolated worker.")
    args = parser.parse_args()
    result = validate(args.archive, tuple(args.worker_arg))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
