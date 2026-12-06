# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Fetch, build, and verify the local Windows x64 .NET qualification ZIP."""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import sysconfig
import zipfile
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

from commentary_lab.kokoro import DEFAULT_MODEL_DIR
from commentary_lab.worker import verify_assets

from .build_runtime import BUILD_MANIFEST, CRT_FILES, ROOT, _copy, _copy_crt, _write_archive
from .download_kokoro import MANIFEST, download, sha256_file
from .runtime_sbom import EIGEN_REVISION, EIGEN_SOURCE_ARCHIVE, ONNX_REVISION, ONNX_SOURCE, ONNX_SOURCE_ARCHIVE, write_sbom

PROJECT = ROOT / "src/runtime-dotnet"
SDK = "10.0.404"
SDK_SHA512 = ("330ddd2665b43cd2e428216a0d8ea1ac7bb19b5434fdc530e62010dc3b52823a620"
              "bf95489d628e1ed6f5122401793ee4887cca4a019122361a1231497f632ee")
SDK_URL = f"https://builds.dotnet.microsoft.com/dotnet/Sdk/{SDK}/dotnet-sdk-{SDK}-win-x64.zip"
VERSION = ElementTree.parse(PROJECT / "CommentaryWorker.csproj").findtext("./PropertyGroup/Version")
DEFAULT_OUTPUT = Path(f"output/distribution/poc-07/commentary-lab-{VERSION}-win-x64-internal")
RUNTIME = "10.0.15"
RUNTIME_SHA256 = "7423f58917342b9e4bf276fb164d5726d2c90fe2fe989c552b9e39056256a035"
NUGET_SHA256 = {
    "Microsoft.ML.OnnxRuntime": "a9150bc2992cbbb6722070da9910e1ffa989a8bfc67bdd5bb8e745ca755641db",
    "Microsoft.ML.OnnxRuntime.Managed": "7a353aae8873bcd621ba959f23ded579c9b116a018eca7af6242d05ee3a4e753",
    "System.Numerics.Tensors": "b750243c36002a62b28b1ac5d3fbc284ad340ba1494cc36aca110611a0b1f959",
}
UCCHARAN_VERSION = "1.2.1"
UCCHARAN = f"uccharan-c-{UCCHARAN_VERSION}-windows-x64"
UCCHARAN_SHA256 = "8023c33f288f7c479d160928a69055a43ab1e7e598d0d9a1b30b1379254fde93"
UCCHARAN_URL = f"https://github.com/cB-Sigma/uccharan/releases/download/v{UCCHARAN_VERSION}/{UCCHARAN}.zip"
REUSED_INPUTS = {"vc_redist.x64.exe", "kokoro-onnx-model-card.md",
                 "kokoro-original-model-card.md", "kokoro-voices.md"}
GUIDES = {
    "THIRD_PARTY_NOTICES.md": "THIRD_PARTY_NOTICES.md",
    "docs/architecture/runtime-protocol.md": "PROTOCOL.md",
    "docs/architecture/windows-distribution.md": "DISTRIBUTION.md",
    "docs/architecture/windows-host-integration.md": "HOST-INTEGRATION.md",
    "docs/architecture/runtime-dependency-assessment.md": "DEPENDENCY-ASSESSMENT.md",
}


def build_inputs(inputs: Path, fetch: bool) -> dict[str, tuple[Path, str, str]]:
    """Fetch or verify only the inputs consumed by the .NET package."""
    rows = [line.split() for line in BUILD_MANIFEST.read_text(encoding="ascii").splitlines()
            if line and not line.startswith("#")]
    rows = [row for row in rows if row[1] in REUSED_INPUTS]
    rows.append([UCCHARAN_SHA256, f"{UCCHARAN}.zip", UCCHARAN_URL])
    verified = {}
    for digest, name, url in rows:
        path = inputs / name
        if not path.is_file() or sha256_file(path) != digest:
            if not fetch:
                raise ValueError(f"Missing or invalid build input {name}. Run fetch.")
            download(path, url, digest)
        verified[name] = (path, digest, url)
    return verified


def dotnet(cache: Path, *arguments: str) -> None:
    """Use the project's SDK and an application-specific package cache."""
    environment = dict(os.environ, NUGET_PACKAGES=str(cache),
                       DOTNET_CLI_HOME=str(cache.parent / "poc-07-sdk"),
                       DOTNET_GENERATE_ASPNET_CERTIFICATE="false", DOTNET_CLI_TELEMETRY_OPTOUT="1")
    subprocess.run(["dotnet", *arguments], cwd=PROJECT, env=environment, check=True)


def _dotnet_dependencies(cache: Path, notices: Path) -> tuple[dict, dict[str, Path]]:
    lock = json.loads((PROJECT / "packages.lock.json").read_text(encoding="utf-8"))
    dependencies = {}
    archives = {}
    for name, info in lock["dependencies"]["net10.0"].items():
        version = info["resolved"]
        package = cache / name.lower() / version
        archive = package / f"{name.lower()}.{version}.nupkg"
        digest = sha256_file(archive)
        if digest != NUGET_SHA256[name]:
            raise ValueError(f"NuGet package hash mismatch for {name}.")
        dependencies[name] = {"version": version, "sha256": digest}
        archives[name] = archive
        _package_notices(archive, notices / name)

    name = "microsoft.netcore.app.runtime.win-x64"
    archive = cache / name / RUNTIME / f"{name}.{RUNTIME}.nupkg"
    if sha256_file(archive) != RUNTIME_SHA256:
        raise ValueError("The Microsoft .NET runtime pack failed SHA-256 verification.")
    _package_notices(archive, notices / name)
    dependencies[name] = {"version": RUNTIME, "sha256": RUNTIME_SHA256}
    archives[name] = archive
    return dependencies, archives


def _verify_published_binaries(bundle: Path, archives: dict[str, Path]) -> dict[str, list[str]]:
    manifest = json.loads((bundle / "CommentaryWorker.deps.json").read_text(encoding="utf-8"))
    targets = manifest["targets"][manifest["runtimeTarget"]["name"]]
    verified = {}
    for package, archive in archives.items():
        target = next(value for name, value in targets.items()
                      if name.split("/")[0].removeprefix("runtimepack.").lower() == package.lower())
        runtime_pack = package.startswith("microsoft.netcore.app.runtime.")
        files = []
        with zipfile.ZipFile(archive) as source:
            for kind in ("runtime", "native"):
                for member in target.get(kind, {}):
                    name = Path(member).name
                    if not name.lower().endswith(".dll"):
                        continue
                    if runtime_pack:
                        folder = "lib/net10.0" if kind == "runtime" else "native"
                        member = f"runtimes/win-x64/{folder}/{member}"
                    if sha256_file(bundle / name) != hashlib.sha256(source.read(member)).hexdigest():
                        raise ValueError(f"{name} differs from its pinned NuGet payload.")
                    files.append(name)
        verified[package] = sorted(files)
    declared = {file for files in verified.values() for file in files} | {"CommentaryWorker.dll"}
    if {file.name for file in bundle.glob("*.dll")} != declared:
        raise ValueError("The published DLL inventory differs from the pinned runtime dependency list.")
    return verified


def _package_notices(package: Path, output: Path) -> None:
    with zipfile.ZipFile(package) as source:
        legal = [name for name in source.namelist() if "/" not in name
                 and name.lower().startswith(("license", "thirdpartynotices", "third-party-notices"))]
        if not legal:
            raise ValueError(f"The package lacks a license notice: {package.name}.")
        for name in legal:
            _member(source, name, output / name)


def _member(source: zipfile.ZipFile, member: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source.read(member))


def _copy_guides(bundle: Path) -> None:
    installed = {**GUIDES, "LICENSE": "LICENSE", "NOTICE": "NOTICE",
                 "examples/runtime-csharp/pronunciations.json": "pronunciations.example.json"}
    repository = "https://github.com/PowerCommands/the-commentary-lab/blob/main/"
    for source, target in GUIDES.items():
        path = ROOT / source

        def rebase_link(match: re.Match[str]) -> str:
            link = urlsplit(match[1])
            if link.scheme or link.netloc or not link.path or link.path.startswith(("/", "\\")):
                return match[0]
            linked = (path.parent / link.path).resolve().relative_to(ROOT).as_posix()
            href = installed.get(linked, repository + quote(linked))
            return f"]({href}{'#' + link.fragment if link.fragment else ''})"

        parts = path.read_text(encoding="utf-8").split("```")
        for index in range(0, len(parts), 2):
            parts[index] = re.sub(r"\]\(([^()\s]+)\)", rebase_link, parts[index])
        contents = "```".join(parts)
        (bundle / target).write_text(contents, encoding="utf-8")


def verify_bundle(root: Path) -> int:
    """Verify every installed file and reject Python artifacts."""
    installed = {path.relative_to(root) for path in root.rglob("*") if path.is_file()}
    if any(path.suffix.lower() in {".py", ".pyc", ".pyd", ".whl", ".pth"} or
           any(part.lower().startswith("python") for part in path.parts) for path in installed):
        raise ValueError("A Python file was included in the .NET bundle.")
    inventory = set(verify_assets(root, root / "file-sha256.txt"))
    if installed != inventory | {Path("file-sha256.txt")}:
        raise ValueError("Unexpected files in the distribution directory.")
    return len(inventory)


def verify_archive(root: Path, archive: Path) -> str:
    """Verify the ZIP checksum and compare its content to the verified folder."""
    inventory = root / "file-sha256.txt"
    expected = {name: digest for digest, name in
                (line.split(maxsplit=1) for line in inventory.read_text(encoding="utf-8").splitlines())}
    expected[inventory.name] = sha256_file(inventory)
    digest, name = archive.with_suffix(".zip.sha256").read_text(encoding="ascii").split()
    if archive.name != name or sha256_file(archive) != digest:
        raise ValueError("The archive failed SHA-256 verification.")
    with zipfile.ZipFile(archive) as source:
        if sorted(source.namelist()) != sorted(expected):
            raise ValueError("The ZIP member list differs from the verified folder inventory.")
        for member in source.infolist():
            contents = hashlib.sha256()
            with source.open(member) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    contents.update(block)
            if contents.hexdigest() != expected[member.filename]:
                raise ValueError(f"The ZIP member failed SHA-256 verification: {member.filename}.")
    return digest


def build(inputs: Path, cache: Path, models: Path, output: Path) -> None:
    """Publish from pinned local packages and write a reproducible ZIP and SHA-256."""
    if sysconfig.get_platform() != "win-amd64" or sys.version_info[:2] != (3, 10):
        raise ValueError("Build with Windows x64 Python 3.10 and the pinned .NET SDK.")
    archive = output.with_name(output.name + ".zip")
    checksum = archive.with_suffix(".zip.sha256")
    if any(target.exists() for target in (output, archive, checksum)):
        raise ValueError("Choose a fresh output directory and ZIP name.")
    pinned = build_inputs(inputs, fetch=False)
    entries = verify_assets(models, MANIFEST)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="dotnet-build-", dir=output.parent) as temp:
        work = Path(temp)
        bundle = work / "bundle"
        dependencies, archives = _dotnet_dependencies(cache, work / "licenses")
        dotnet(cache, "restore", "--locked-mode", "--source", str(cache), "-p:NuGetAudit=false")
        dotnet(cache, "build", "-c", "Release", "--no-restore", "--no-incremental")
        dotnet(cache, "publish", "-c", "Release", "--no-build", "-o", str(bundle))
        for file in bundle.iterdir():
            if file.suffix in {".lib", ".pdb"} or file.name == "createdump.exe":
                file.unlink()
        for package, files in _verify_published_binaries(bundle, archives).items():
            dependencies[package]["files"] = files
        (work / "licenses").rename(bundle / "licenses")
        notices = bundle / "licenses"
        _copy_crt(pinned["vc_redist.x64.exe"][0], work, bundle, notices)
        with zipfile.ZipFile(pinned[f"{UCCHARAN}.zip"][0]) as source:
            _member(source, f"{UCCHARAN}/lib/uccharan.dll", bundle / "uccharan.dll")
            for name in ("LICENSE", "NOTICE", "DATA_LICENSES.md"):
                _member(source, f"{UCCHARAN}/{name}", notices / "uccharan" / name)
        for name in REUSED_INPUTS - {"vc_redist.x64.exe"}:
            _copy(pinned[name][0], notices / name)
        for path in entries:
            _copy(models / path, bundle / "models" / path)
        _copy(MANIFEST, bundle / MANIFEST.name)
        for name in ("LICENSE", "NOTICE"):
            _copy(ROOT / name, bundle / name)
        _copy_guides(bundle)
        _copy(ROOT / "examples/runtime-csharp/pronunciations.json", bundle / "pronunciations.example.json")
        source_revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        runtime = {"worker": "CommentaryWorker.exe", "version": VERSION, "protocol": 1, "rid": "win-x64",
                   "sdk": SDK, "sdk_input": {"sha512": SDK_SHA512, "source": SDK_URL},
                   "source_revision": source_revision,
                   "worker_sources": {path.name: sha256_file(path) for path in sorted(PROJECT.iterdir())
                                      if path.suffix in {".cs", ".csproj", ".json"} and path.is_file()},
                   "packaging": {"python": platform.python_version(), "zlib": zlib.ZLIB_RUNTIME_VERSION,
                                 "compression": "Deflate level 6",
                                 "source_sha256": {name: sha256_file(ROOT / "scripts" / name) for name in
                                                   ("build_dotnet_runtime.py", "build_runtime.py", "runtime_sbom.py",
                                                    "download_kokoro.py", "runtime-inputs.txt")}},
                   "model": "onnx/model.onnx", "nuget": dependencies,
                   "model_license": "Apache-2.0", "distribution_status": "internal-technical-integration-candidate",
                   "source_availability": {
                       "onnxruntime": {"revision": ONNX_REVISION, "verified_mirror_commit": ONNX_SOURCE,
                                       **ONNX_SOURCE_ARCHIVE},
                       "eigen": {"version": "5.0.1", "revision": EIGEN_REVISION, "license": "MPL-2.0",
                                 **EIGEN_SOURCE_ARCHIVE},
                   },
                   "model_revision": "1939ad2a8e416c0acfeecc08a694d14ef25f2231",
                   "native_dependencies": {"uccharan": {"version": UCCHARAN_VERSION, "license": "Apache-2.0",
                                                        "input": f"{UCCHARAN}.zip",
                                                        "data_terms": "licenses/uccharan/DATA_LICENSES.md"},
                                           "visual_cpp": {"version": "14.44.35211.0", "license": "Microsoft software terms"}},
                   "build_inputs": {name: {"sha256": pin[1], "source": pin[2]}
                                    for name, pin in pinned.items()}}
        (bundle / "runtime-manifest.json").write_text(
            json.dumps(runtime, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        write_sbom(bundle, runtime, entries, CRT_FILES)
        (bundle / "file-sha256.txt").write_text(
            "".join(f"{sha256_file(path)}  {path.relative_to(bundle).as_posix()}\n"
                    for path in sorted(bundle.rglob("*")) if path.is_file()), encoding="utf-8")
        print(f"Verified {verify_bundle(bundle)} distribution files.")
        temporary_zip = work / "runtime.zip"
        _write_archive(bundle, temporary_zip)
        digest = sha256_file(temporary_zip)
        bundle.rename(output)
        temporary_zip.rename(archive)
        checksum.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
        print(f"{archive}\n{digest}")


def main() -> int:
    """Invoke an explicit input-fetch, local build, or verification."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("fetch", "build", "verify"))
    parser.add_argument("--inputs", type=Path, default=Path("output/poc-03-inputs"))
    parser.add_argument("--nuget-cache", type=Path, default=Path("output/poc-05-nuget"))
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        if args.mode == "fetch":
            build_inputs(args.inputs.resolve(), fetch=True)
            dotnet(args.nuget_cache.resolve(), "restore", "--locked-mode",
                   "--source", "https://api.nuget.org/v3/index.json")
        elif args.mode == "build":
            build(args.inputs.resolve(), args.nuget_cache.resolve(),
                  args.model_dir.resolve(), args.output.resolve())
        else:
            count = verify_bundle(args.output)
            archive = args.output.with_name(args.output.name + ".zip")
            digest = verify_archive(args.output, archive)
            print(f"Verified {count} distribution files and ZIP {digest}.")
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Packaging failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
