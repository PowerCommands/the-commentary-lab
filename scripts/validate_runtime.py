# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Exercise an extracted ZIP with Windows file permissions and a restricted environment."""

import argparse
import csv
import ctypes
import json
import os
import shutil
import subprocess
import wave
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from commentary_lab.worker import verify_assets

from .build_runtime import DEFAULT_OUTPUT
from .build_dotnet_runtime import verify_bundle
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


def _dotnet_modules(client: RuntimeClient, install: Path) -> list[str]:
    # Inspect the live process so an installed system CLR or CRT cannot mask a missing file.
    launcher = _system_tool("WindowsPowerShell/v1.0/powershell.exe")
    modules = subprocess.check_output(
        [str(launcher), "-NoProfile", "-NonInteractive", "-Command",
         f"[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
         f"(Get-Process -Id {client.process.pid}).Modules | ForEach-Object {{ $_.FileName }}"],
        encoding="utf-8", timeout=30,
    )
    loaded = {Path(value).name.lower(): Path(value) for value in modules.splitlines() if value}
    expected = {"coreclr.dll", "hostfxr.dll", "hostpolicy.dll", "onnxruntime.dll", "uccharan.dll",
                "msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"}
    missing = expected - loaded.keys()
    external = {name for name in expected & loaded.keys()
                if loaded[name].resolve().parent != install.resolve()}
    if missing or external:
        raise ValueError(f"Native modules missing: {sorted(missing)}. External: {sorted(external)}.")
    if any(name.startswith("python") for name in loaded):
        raise ValueError("The .NET worker loaded a Python runtime.")
    return sorted(expected)


def _network_endpoints(client: RuntimeClient) -> list[str]:
    rows = subprocess.check_output([str(_system_tool("netstat.exe")), "-ano"],
                                   text=True, timeout=30)
    return [line.strip() for line in rows.splitlines()
            if line.split() and line.split()[-1] == str(client.process.pid)
            and line.split()[0] in {"TCP", "UDP"}]


def _dotnet_protocol(client: RuntimeClient, ordinary: dict, wav: bytes) -> dict:
    client.send_raw(b" " * (64 * 1024) + b"\n")
    _, oversized = client.expect("error")
    client.send_raw(b'{"id":"invalid","op":"\xff"}\n')
    _, malformed = client.expect("error")
    if (oversized["code"], malformed["code"]) != ("line_too_large", "invalid_json"):
        raise ValueError("The .NET worker failed to reject malformed line input.")

    fields = {"voice": ordinary["voice"], "speed": 0.98, "include_phonemes": True,
              "phoneme_chunks": ordinary["phonemes"][0]}
    _, exact = client.synthesize(**fields)
    if exact != wav:
        raise ValueError("Sending identical phonemes did not reproduce the native WAV.")
    if not any("ʃəvˈɔn" in chunk for chunk in ordinary["phonemes"][0]):
        raise ValueError("The literal Unicode pronunciation override was lost.")
    invalid = client.send("synthesize", voice=fields["voice"], phoneme_chunks=["☃"])
    client.expect("accepted", invalid)
    _, error = client.expect("error", invalid)
    if error["code"] != "invalid_text":
        raise ValueError("Unsupported phoneme input did not produce invalid_text.")
    return {"bounded_utf8_framing": True, "exact_phoneme_replay": True}


def _exercise_worker(install: Path, cwd: Path, arguments: tuple[str, ...], dictionary: Path | None) -> dict:
    dotnet = (install / "CommentaryWorker.exe").is_file()
    if dictionary:
        arguments = (*arguments, "--pronunciation-dictionary", str(dictionary))
    with RuntimeClient(install, cwd=cwd, isolated=True, arguments=arguments) as client:
        client.expect("starting")
        _, ready = client.expect("ready")
        voices = client.send("voices")
        _, inventory = client.expect("voices", voices)
        expected_voices = sorted(path.stem for path in (install / "models/voices").glob("*.bin"))
        if len(expected_voices) != 28 or sorted(inventory["voices"]) != expected_voices:
            raise ValueError("The installed voice catalogue is incomplete.")
        endpoints_at_ready = _network_endpoints(client) if dotnet else []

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
        request = {"voice": "bf_emma", "profile": "conversational", "text": text,
                   "include_phonemes": True}
        message = {"op": "synthesize", "id": "utf8", **request}
        client.send_raw(json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\r\n")
        client.expect("accepted", "utf8")
        _, first = client.expect("completed", "utf8")
        result, wav = client.synthesize(**request)
        if first["audio_seconds"] != result["audio_seconds"]:
            raise ValueError("Repeated requests produced different durations.")
        duration = _validate_wav(wav)
        additional = {}
        if dotnet:
            additional = _dotnet_protocol(client, result, wav)
            if dictionary:
                _dictionary_checks(client)
                additional["dictionary_precedence_and_accents"] = True
                for voice in expected_voices:
                    _, sample = client.synthesize(voice=voice, text="Ready.")
                    _validate_wav(sample)
                additional["verified_voice_wavs"] = len(expected_voices)
            native = _dotnet_modules(client, install)
            if endpoints_at_ready or _network_endpoints(client):
                raise ValueError("The worker had a TCP or UDP endpoint during local validation.")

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
        if not dotnet:
            native = [line for line in client.diagnostics().splitlines() if line.startswith("Loaded ")]
            for dll in ("python310.dll", "msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
                if f"Loaded {dll} app-local=True" not in native:
                    raise ValueError(f"The worker did not report an app-local module for {dll}. {native}")
        return {
            "voices": len(inventory["voices"]), "protocol": ready["protocol"],
            "completed": (6 if dotnet else 5) + (4 + len(expected_voices) if dictionary else 0),
            "invalid_voice": True, "failed_then_recovered": True,
            "readiness": True, "fifo_shutdown": True, "utf8_request": True,
            "wav_duration_seconds": duration, "app_local_modules": native, **additional,
        }


def _dictionary_checks(client: RuntimeClient) -> None:
    for voice, accent in (("am_michael", "wˈʊstɚ"), ("bm_george", "wˈʊstə")):
        result, wav = client.synthesize(text="Nguyen met Siobhan in Worcester. Qzxwv and Zyvraq!",
                                        voice=voice, include_phonemes=True)
        actual = " ".join(result["phonemes"][0])
        for expected in ("wˈɪn", "ʃəvˈɔn", accent, "kˈwɪks", "zˈɪvɹæk!"):
            if expected not in actual:
                raise ValueError(f"Dictionary or built-in pronunciation missing for {voice}.")
        _validate_wav(wav)
        result, _ = client.synthesize(text="[Nguyen](/həlˈO/).", voice=voice, include_phonemes=True)
        if result["phonemes"] != [["həlˈO."]]:
            raise ValueError("Inline pronunciation did not override the dictionary.")


def _invalid_dictionaries(install: Path, cwd: Path, arguments: tuple[str, ...]) -> list[str]:
    samples = {"missing": None, "malformed": b"[", "oversized": b" " * (256 * 1024 + 1),
               "unsupported": '[{"text":"term","ipa":"☃"}]'.encode()}
    for name, data in samples.items():
        path = cwd / f"{name}.json"
        if data is not None:
            path.write_bytes(data)
        with RuntimeClient(install, cwd=cwd, isolated=True,
                           arguments=(*arguments, "--pronunciation-dictionary", str(path))) as client:
            client.expect("starting")
            _, error = client.expect("error")
            if error["code"] != "invalid_configuration" or client.process.wait(timeout=20) != 1:
                raise ValueError(f"Startup did not reject the {name} pronunciation dictionary.")
    return list(samples)


def _broken_response_pipe(install: Path, cwd: Path, arguments: tuple[str, ...]) -> int:
    # A host that disconnects immediately must not leave the child running.
    command = [str(install / "CommentaryWorker.exe"), *arguments]
    with subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as child:
        child.stdout.close()
        try:
            child.stdin.close()
            status = child.wait(timeout=20)
            # Windows console streams can discard a write to a closed pipe.
            if status not in (0, 1):
                raise ValueError(f"The disconnected worker exited with unexpected status {status}.")
            return status
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def validate(archive: Path, arguments: tuple[str, ...] = (), dictionary_source: Path | None = None) -> dict:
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
        dotnet = (install / "CommentaryWorker.exe").is_file()
        dictionary = None
        if dictionary_source is not None:
            if not dotnet:
                raise ValueError("Dictionary validation requires the native .NET distribution.")
            dictionary = cwd / "Custom pronunciations 日本語.json"
            shutil.copyfile(dictionary_source, dictionary)
        # Generic W includes SYNCHRONIZE, which can also prevent read/execute opens.
        _acl(install, "/deny", f"*{sid}:(OI)(CI)(WD,AD,WEA,WA,DE,DC)")
        try:
            checked = (install, install / "models", install / "licenses") if dotnet else (
                install, install / "python", install / "app/commentary_lab")
            for directory in checked:
                try:
                    (directory / "write-check").write_bytes(b"should be denied")
                except PermissionError:
                    continue
                raise ValueError("The install directory allowed writes during isolation validation.")
            results = _exercise_worker(install, cwd, arguments, dictionary)
            if dotnet:
                file_count = verify_bundle(install)
            else:
                assets = verify_assets(install, install / "file-sha256.txt")
                included = {path.relative_to(install) for path in install.rglob("*") if path.is_file()}
                if included != set(assets) | {Path("file-sha256.txt")}:
                    raise ValueError("Running the worker changed the installed file inventory.")
                file_count = len(assets)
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
        isolation = ({"app_local_dotnet": True, "python_artifacts_absent": True,
                      "worker_network_endpoint_snapshots_clear": True, "clean_vm": False}
                     if dotnet else {"isolated_sys_path": True, "python_network_calls_blocked": True})
        if dictionary:
            results["invalid_dictionaries_rejected"] = _invalid_dictionaries(install, cwd, arguments)
            results["broken_response_pipe_exited"] = True
            results["broken_response_pipe_exit_status"] = _broken_response_pipe(install, cwd, arguments)
        return {
            **results, "missing_model_rejected": True, "corrupted_model_rejected": True,
            "read_only_install": True, "verified_distribution_files": file_count,
            "windows_system32_only_on_path": True, "different_working_directory": True,
            "spaced_unicode_install_path": True, "elevated_administrator": elevated, **isolation,
        }


def main() -> int:
    """Write the local ZIP validation results as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_OUTPUT.with_suffix(".zip"))
    parser.add_argument("--output", type=Path, default=Path("output/benchmarks/poc-03-isolation.json"))
    parser.add_argument("--worker-arg", action="append", default=[],
                        help="Forward one argument to the isolated worker.")
    parser.add_argument("--pronunciation-dictionary", type=Path, help="Run POC 06 tests with the example dictionary.")
    args = parser.parse_args()
    result = validate(args.archive, tuple(args.worker_arg), args.pronunciation_dictionary)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
