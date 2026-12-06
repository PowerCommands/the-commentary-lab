# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Describe the exact deployable Windows assets using CycloneDX 1.6."""

import json
from pathlib import Path

from .download_kokoro import sha256_file

ONNX_REVISION = "fab30a46491a40f5e4c968b80e8a59acbbb91b53"
ONNX_SOURCE = f"https://github.com/mlilabs/onnxruntime/commit/{ONNX_REVISION}"
ONNX_SOURCE_ARCHIVE = {
    "source": f"https://codeload.github.com/mlilabs/onnxruntime/tar.gz/{ONNX_REVISION}",
    "sha256": "b5e568e990dd07f9f8a48277baeded007db338156d0f2c6fc1e75de4340b0a68",
}
EIGEN_REVISION = "bc3b39870ecb690a623a3f49149a358b95c5781d"
EIGEN_SOURCE_ARCHIVE = {
    "source": f"https://codeload.github.com/eigen-mirror/eigen/zip/{EIGEN_REVISION}",
    "sha256": "851549d5c28971ba2ed322e764f3c05929235d37187caa252f0019e9755c6b89",
}
DOTNET_SOURCE = "https://github.com/dotnet/runtime/commit/8e0f8ed2312954727f8919d7d1c2f78b483b4ee7"
TENSORS_SOURCE = "https://github.com/dotnet/runtime/commit/9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3"
UCCHARAN_SOURCE = "https://github.com/cB-Sigma/uccharan/commit/9886cb708ab67b184c4e516e7edf29ce2b0e306b"


def _file(bundle: Path, path: str, kind: str = "file") -> dict:
    return {"type": kind, "bom-ref": f"file:{path}", "name": path,
            "hashes": [{"alg": "SHA-256", "content": sha256_file(bundle / path)}]}


def _reference(kind: str, url: str, digest: str | None = None) -> dict:
    result = {"type": kind, "url": url}
    if digest:
        result["hashes"] = [{"alg": "SHA-256", "content": digest}]
    return result


def _license(identifier: str) -> list[dict]:
    return [{"license": {"id": identifier}}]


def write_sbom(bundle: Path, manifest: dict, model_files: list[Path], crt_files: tuple[str, ...]) -> None:
    """Include deployed files, owners, input digests and unresolved embedded content."""
    app = "commentary-lab-worker"
    model = manifest["model_revision"]
    model_repo = "https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX"
    worker = {"type": "application", "bom-ref": app, "name": "The Commentary Lab",
              "version": manifest["version"], "licenses": _license("Apache-2.0"),
              "copyright": "Copyright 2027 PowerCommands",
              "components": [_file(bundle, name) for name in
                             ("CommentaryWorker.exe", "CommentaryWorker.dll",
                              "CommentaryWorker.deps.json", "CommentaryWorker.runtimeconfig.json")]}
    assets = []
    for path in model_files:
        component = _file(bundle, f"models/{path.as_posix()}",
                          "machine-learning-model" if path.suffix == ".onnx" else "data")
        component.update(version=model, licenses=_license("Apache-2.0"),
                         externalReferences=[_reference("distribution", f"{model_repo}/resolve/{model}/{path.as_posix()}")])
        assets.append(component)

    packages = []
    sources = {"Microsoft.ML.OnnxRuntime": ONNX_SOURCE, "Microsoft.ML.OnnxRuntime.Managed": ONNX_SOURCE,
               "System.Numerics.Tensors": TENSORS_SOURCE, "microsoft.netcore.app.runtime.win-x64": DOTNET_SOURCE}
    for name, info in manifest["nuget"].items():
        version = info["version"]
        package = name.lower()
        component = {
            "type": "library", "bom-ref": name, "name": name, "version": version,
            "purl": f"pkg:nuget/{name}@{version}", "licenses": _license("MIT"),
            "copyright": "Microsoft Corporation",
            "externalReferences": [
                _reference("vcs", sources[name]),
                _reference("distribution", f"https://api.nuget.org/v3-flatcontainer/{package}/{version}/"
                           f"{package}.{version}.nupkg", info["sha256"]),
            ],
            "components": [_file(bundle, path) for path in info["files"]],
        }
        if name == "Microsoft.ML.OnnxRuntime":
            component["externalReferences"].append(
                _reference("distribution", ONNX_SOURCE_ARCHIVE["source"], ONNX_SOURCE_ARCHIVE["sha256"]))
            component["description"] = (
                "The signed package identifies the mirrored Git revision. Its source pins Eigen 5.0.1. "
                "The exact inventory of linked Windows CPU components remains under review.")
        packages.append(component)

    inputs = manifest["build_inputs"]
    native = manifest["native_dependencies"]
    uccharan = native["uccharan"]
    components = [
        *packages, *assets,
        {"type": "library", "bom-ref": "uccharan", "name": "uccharan C ABI", "version": uccharan["version"],
         "licenses": _license("Apache-2.0"), "copyright": "Abhinav Gautam and the uccharan contributors",
         "externalReferences": [_reference("vcs", UCCHARAN_SOURCE),
                                _reference("distribution", inputs[uccharan["input"]]["source"],
                                           inputs[uccharan["input"]]["sha256"])],
         "components": [
             _file(bundle, "uccharan.dll"),
             {"type": "data", "bom-ref": "uccharan-misaki", "name": "Compiled US and GB Misaki lexicons",
              "version": "0.9.4", "description": "Original dictionary provenance pending."},
             {"type": "data", "bom-ref": "uccharan-language-data", "name": "Other compiled language packs and rules",
              "version": uccharan["version"],
              "description": "CMUdict, authored rules, Unicode and other data. Exact embedded source lineage pending."},
         ]},
        {"type": "library", "bom-ref": "visual-cpp", "name": "Microsoft Visual C++ app-local CRT",
         "version": native["visual_cpp"]["version"], "copyright": "Microsoft Corporation",
         "licenses": [{"license": {"name": "Microsoft Software License Terms"}}],
         "externalReferences": [_reference("distribution", inputs["vc_redist.x64.exe"]["source"],
                                           inputs["vc_redist.x64.exe"]["sha256"])],
         "components": [_file(bundle, name) for name in crt_files]},
    ]
    transitive = {"Microsoft.ML.OnnxRuntime.Managed", "System.Numerics.Tensors"}
    bom = {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "metadata": {"component": worker},
        "components": components,
        "dependencies": [
            {"ref": app, "dependsOn": [item["bom-ref"] for item in components if item["bom-ref"] not in transitive]},
            {"ref": "Microsoft.ML.OnnxRuntime", "dependsOn": ["Microsoft.ML.OnnxRuntime.Managed", "visual-cpp"]},
            {"ref": "Microsoft.ML.OnnxRuntime.Managed", "dependsOn": ["System.Numerics.Tensors"]},
        ],
        "compositions": [{"aggregate": "incomplete", "assemblies": [app],
                          "dependencies": ["uccharan", "Microsoft.ML.OnnxRuntime"]}],
    }
    (bundle / "software-bill-of-materials.cdx.json").write_text(
        json.dumps(bom, sort_keys=True, indent=2) + "\n", encoding="utf-8")
