# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Download and verify the English Kokoro-82M ONNX assets."""

import argparse
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

REVISION = "1939ad2a8e416c0acfeecc08a694d14ef25f2231"
SOURCE = f"https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/{REVISION}"
MANIFEST = Path(__file__).with_name("kokoro-sha256.txt")
VARIANT_MANIFEST = Path(__file__).with_name("kokoro-variants-sha256.txt")
BLOCK_SIZE = 1024 * 1024


def model_manifest(model: str) -> str:
    """Return a verification manifest covering one model and the shared English assets."""
    reference = MANIFEST.read_text(encoding="ascii").splitlines()
    if model == "model.onnx":
        return "\n".join(reference) + "\n"
    selected = next((
        row for row in VARIANT_MANIFEST.read_text(encoding="ascii").splitlines()
        if row.split()[1] == f"onnx/{model}"
    ), None)
    if selected is None:
        raise ValueError(f"No pinned checksum for model {model!r}.")
    return "\n".join([selected, *(row for row in reference
                                  if row.split()[1] != "onnx/model.onnx")]) + "\n"


def sha256_file(path: Path) -> str:
    """Return the file's SHA-256 without loading it into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(BLOCK_SIZE), b""):
            digest.update(block)
    return digest.hexdigest()


def download(path: Path, url: str, expected: str) -> None:
    """Publish the asset only after its complete download matches the manifest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as target:
        temporary = Path(target.name)
    try:
        with urlopen(url, timeout=60) as source, temporary.open("wb") as target:
            for block in iter(lambda: source.read(BLOCK_SIZE), b""):
                target.write(block)
        actual = sha256_file(temporary)
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {path.name}: {actual}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    """Download the pinned assets or verify an existing local copy."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path("models/kokoro-v1.0"))
    parser.add_argument("--verify-only", action="store_true", help="Check without networking.")
    parser.add_argument("--variants", action="store_true",
                        help="Also obtain all seven pinned experimental ONNX exports.")
    args = parser.parse_args()
    rows = MANIFEST.read_text(encoding="ascii").splitlines()
    if args.variants:
        rows.extend(VARIANT_MANIFEST.read_text(encoding="ascii").splitlines())
    for row in rows:
        expected, asset = row.split()
        path = args.model_dir / asset
        try:
            if not (path.is_file() and sha256_file(path) == expected):
                if args.verify_only:
                    raise ValueError("File missing or SHA-256 mismatch")
                print(f"Downloading {asset}", flush=True)
                download(path, f"{SOURCE}/{asset}", expected)
            print(f"Verified {asset}")
        except (OSError, ValueError) as error:
            parser.exit(1, f"{asset}: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
