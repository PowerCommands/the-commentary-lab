# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Fetch build inputs, assemble a Windows x64 runtime ZIP, or verify its extracted files."""

import argparse
import base64
import hashlib
import json
import os
import struct
import subprocess
import sys
import sysconfig
import tarfile
import zipfile
from importlib.metadata import distribution
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from commentary_lab.kokoro import DEFAULT_MODEL_DIR
from commentary_lab.worker import verify_assets

from .download_kokoro import MANIFEST, download, model_manifest, sha256_file

ROOT = Path(__file__).resolve().parents[1]
BUILD_MANIFEST = Path(__file__).with_name("runtime-inputs.txt")
DEFAULT_OUTPUT = Path("output/distribution/commentary-lab-win-x64-poc03")
TAGGER = "en_core_web_sm-3.8.0-py3-none-any.whl"
PYTHON_ZIP = "python-3.10.11-embed-amd64.zip"
CRT_FILES = ("msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll")
SKIP_METADATA = {"INSTALLER", "direct_url.json", "REQUESTED", "RECORD"}


def _copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    copyfile(source, target)


def _test_file(item: Path) -> bool:
    if item.parts[0] not in {"numpy", "spacy", "sympy", "thinc"}:
        return False
    legal = ("LICENSE", "LICENCE", "COPYING", "COPYRIGHT", "NOTICE", "AUTHORS")
    return "tests" in item.parts[:-1] and not item.name.upper().startswith(legal)


def _vendor_packages(target: Path, trim_tests: bool) -> dict[str, str]:
    # Import the build environment's pinned packaging helper, not a second resolver.
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    constraints = {
        canonicalize_name(name): version
        for line in (ROOT / "constraints-windows.txt").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
        for name, version in (line.split("=="),)
    }
    project = distribution("the-commentary-lab")
    pending = [Requirement(item) for item in project.requires if
               Requirement(item).marker is None or
               Requirement(item).marker.evaluate({"extra": "cpu"})]
    inventory = {}
    while pending:
        requirement = pending.pop()
        name = canonicalize_name(requirement.name)
        if name in inventory:
            continue
        package = distribution(name)
        if package.version != constraints.get(name) or not requirement.specifier.contains(
            package.version
        ):
            raise ValueError(f"{name} {package.version} does not match the pinned CPU environment.")
        if not package.files:
            raise ValueError(f"{name} has no installed file inventory.")
        inventory[name] = package.version
        if name == "docopt":
            # The pinned release is an sdist. Copy exact source and its license below.
            continue
        for item in package.files:
            if ".." in item.parts or "__pycache__" in item.parts or item.suffix == ".pyc":
                continue
            if item.parent.name.endswith(".dist-info") and item.name in SKIP_METADATA:
                continue
            if trim_tests and _test_file(item):
                continue
            origin = package.locate_file(item)
            if item.hash is not None:
                digest = hashlib.new(item.hash.mode, origin.read_bytes()).digest()
                if base64.urlsafe_b64encode(digest).decode().rstrip("=") != item.hash.value:
                    raise ValueError(f"The installed file {item} failed its wheel RECORD check.")
            _copy(origin, target / item)
        for entry in package.requires or ():
            dependency = Requirement(entry)
            if dependency.marker is None or dependency.marker.evaluate({"extra": ""}):
                pending.append(dependency)
    return inventory


def _extract_cab(blob: bytes, offset: int, output: Path, name: str) -> None:
    # The offsets apply to the SHA-256-pinned Microsoft installer only.
    size = struct.unpack_from("<I", blob, offset + 8)[0]
    if blob[offset:offset + 4] != b"MSCF" or size < 36 or offset + size > len(blob):
        raise ValueError("The Microsoft installer has an unexpected cabinet layout.")
    cab = output.parent / name
    cab.write_bytes(blob[offset:offset + size])
    output.mkdir()
    _expand(cab, output)


def _expand(cab: Path, output: Path) -> None:
    executable = Path(os.environ["SystemRoot"]) / "System32" / "expand.exe"
    subprocess.run([str(executable), "-F:*", str(cab), str(output)],
                   check=True, stdout=subprocess.DEVNULL)


def _copy_crt(installer: Path, work: Path, target: Path, notices: Path) -> None:
    blob = installer.read_bytes()
    ui = work / "installer-ui"
    payload = work / "installer-payload"
    _extract_cab(blob, 479744, ui, "ui.cab")
    _extract_cab(blob, 686152, payload, "payload.cab")
    _copy(ui / "u4", notices / "microsoft-visual-cpp-2022-license.rtf")
    # a12 is cab1.cab from the x64 Minimum Runtime MSI in this signed installer.
    native = work / "crt"
    native.mkdir()
    _expand(payload / "a12", native)
    for name in CRT_FILES:
        _copy(native / f"{name}_amd64", target / name)


def _write_archive(bundle: Path, archive: Path) -> None:
    # Stable file order, timestamps and permissions for repeated builds from the same inputs.
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as target:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                entry = zipfile.ZipInfo(path.relative_to(bundle).as_posix(), (2020, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = 0o644 << 16
                with path.open("rb") as source, target.open(entry, "w") as member:
                    for block in iter(lambda: source.read(1024 * 1024), b""):
                        member.write(block)


def build(
    inputs: Path, model_dir: Path, output: Path, *, model: str = "model.onnx",
    trim_tests: bool = False,
) -> None:
    """Assemble verified local inputs into an extracted directory and sibling ZIP."""
    if sysconfig.get_platform() != "win-amd64" or sys.version_info[:2] != (3, 10):
        raise ValueError("Build with the pinned Windows x64 Python 3.10 environment.")
    archive = output.with_suffix(".zip")
    if output.exists() or archive.exists():
        raise ValueError("Choose a fresh --output directory and ZIP name.")
    downloads = [row.split() for row in BUILD_MANIFEST.read_text(encoding="ascii").splitlines()
                 if row and not row.startswith("#")]
    for expected, name, _ in downloads:
        if not (inputs / name).is_file() or sha256_file(inputs / name) != expected:
            raise ValueError(f"Missing or invalid build input {name}. Run fetch.")
    checksums = model_manifest(model)

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="runtime-build-", dir=output.parent) as temp:
        work = Path(temp)
        bundle = work / "bundle"
        python = bundle / "python"
        notices = bundle / "licenses"
        bundle.mkdir()
        manifest = bundle / MANIFEST.name
        manifest.write_bytes(checksums.encode("ascii"))
        assets = verify_assets(model_dir, manifest)
        if model != "model.onnx":
            (bundle / "runtime-model.txt").write_bytes(f"{model}\n".encode("ascii"))
        with zipfile.ZipFile(inputs / PYTHON_ZIP) as embedded:
            embedded.extractall(python)
        (python / "python310._pth").write_bytes(
            b"python310.zip\n.\n../app\n../packages\n"
        )
        _copy_crt(inputs / "vc_redist.x64.exe", work, python, notices)
        packages = _vendor_packages(bundle / "packages", trim_tests)
        with tarfile.open(inputs / "docopt-0.6.2.tar.gz", mode="r:gz") as source:
            for name, target in (
                ("docopt.py", bundle / "packages/docopt.py"),
                ("LICENSE-MIT", notices / "docopt-LICENSE-MIT"),
            ):
                with source.extractfile(f"docopt-0.6.2/{name}") as member:
                    target.write_bytes(member.read())
        with zipfile.ZipFile(inputs / TAGGER) as tagger:
            tagger.extractall(bundle / "packages")
        packages["en-core-web-sm"] = "3.8.0"
        for path in sorted((ROOT / "src/commentary_lab").glob("*.py")):
            _copy(path, bundle / "app/commentary_lab" / path.name)
        _copy(ROOT / "scripts/runtime_entry.py", bundle / "worker.py")
        for asset in assets:
            _copy(model_dir / asset, bundle / "models" / asset)
        for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
            _copy(ROOT / name, bundle / name)
        _copy(ROOT / "docs/architecture/runtime-protocol.md", bundle / "PROTOCOL.md")
        for _, name, _ in downloads:
            if name.endswith(".md") or name.endswith("LICENSE.txt"):
                _copy(inputs / name, notices / name)
            elif name.endswith(".tar.gz"):
                _copy(inputs / name, notices / "source" / name)
        (bundle / "runtime-packages.json").write_text(
            json.dumps(packages, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        files = sorted(path for path in bundle.rglob("*") if path.is_file())
        (bundle / "file-sha256.txt").write_text(
            "".join(f"{sha256_file(path)}  {path.relative_to(bundle).as_posix()}\n"
                    for path in files),
            encoding="utf-8",
        )
        temporary_zip = work / "distribution.zip"
        _write_archive(bundle, temporary_zip)
        bundle.rename(output)
        temporary_zip.rename(archive)
    print(output)
    print(archive)


def main() -> int:
    """Run a single packaging command."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("fetch", "build", "verify"))
    parser.add_argument("--inputs", type=Path, default=Path("output/poc-03-inputs"))
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--model", default="model.onnx", help="Build with this pinned ONNX export.")
    parser.add_argument("--trim-tests", action="store_true",
                        help="Omit upstream test suites from selected scientific packages.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        if args.mode == "fetch":
            for row in BUILD_MANIFEST.read_text(encoding="ascii").splitlines():
                if row and not row.startswith("#"):
                    expected, name, url = row.split()
                    path = args.inputs / name
                    if not path.is_file() or sha256_file(path) != expected:
                        download(path, url, expected)
                    print(f"Verified {name}")
        elif args.mode == "build":
            build(args.inputs.resolve(), args.model_dir.resolve(), args.output.resolve(),
                  model=args.model, trim_tests=args.trim_tests)
        else:
            assets = verify_assets(args.output, args.output / "file-sha256.txt")
            files = {path.relative_to(args.output) for path in args.output.rglob("*")
                     if path.is_file()}
            if files != set(assets) | {Path("file-sha256.txt")}:
                raise ValueError("Unexpected files in the distribution directory.")
            print(f"Verified {len(assets)} distribution files.")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Packaging failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
