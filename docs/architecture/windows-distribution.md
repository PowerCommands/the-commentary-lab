# Windows x64 native distribution

The POC 06 ZIP is a local qualification candidate. It contains a self-contained .NET 10 console worker, the CPU inference libraries, the English frontend, Kokoro FP32 and 28 voice packs. Commercial redistribution, clean-machine validation, and maintainer listening are tracked in the [POC 06 report](../phases/POC-006-native-runtime-qualification-and-release-readiness.md). See the [third-party review](../../THIRD_PARTY_NOTICES.md#poc-06-redistribution-assessment) before sharing any archive.

## Installed files

| Path | Purpose |
|---|---|
| `CommentaryWorker.exe`, `CommentaryWorker.dll`, `CommentaryWorker.*.json` | Worker, application assembly, and .NET dependency and runtime configuration |
| `*.dll` in the root | App-local .NET, ONNX Runtime, uccharan, and Microsoft C++ libraries |
| `models/onnx/model.onnx`, `models/tokenizer.json`, `models/voices/*.bin` | Pinned graph, vocabulary, and voices |
| `kokoro-sha256.txt` | Startup model asset checksum manifest |
| `runtime-manifest.json`, `file-sha256.txt` | Build inputs and dependency versions, plus SHA-256 for each delivered file except the inventory itself |
| `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`, `licenses/` | Project and upstream terms and credits |
| `PROTOCOL.md`, `DISTRIBUTION.md`, `pronunciations.example.json` | Integration contract, distribution guide, and opt-in dictionary example |

Use the ZIP's SHA-256 sidecar to check transfer integrity. The host should trust the source of the ZIP and sidecar, install the entire folder as a unit, and restrict writes to the executable, libraries, manifests, and model files. The worker verifies its model assets at startup. The packaging verifier independently checks the complete folder and each ZIP member. The installed worker needs no Python, system .NET, SDK, package manager, elevated token, runtime download, or writable installation folder. Windows supplies its system libraries, including the Universal CRT. Application audio buffers and user configuration belong outside the install directory.

## Reproduce the build

Use the pinned Windows x64 SDK and the local [development inputs](../../README.md#poc-05-python-free-windows-worker). Run the build twice from the repository root at distinct fresh paths. An explicit `fetch` can populate the dependency cache before an offline build. Keep the POC 05 archive at its original path for comparison.

```powershell
$python = '.\.venv\Scripts\python.exe'
$candidate = 'output/distribution/poc-06/commentary-lab-win-x64-dotnet'
$second = 'output/distribution/reproduction/poc-06/commentary-lab-win-x64-dotnet'
& $python scripts/download_kokoro.py --verify-only
& $python -m scripts.build_dotnet_runtime build --output $candidate
& $python -m scripts.build_dotnet_runtime build --output $second
& $python -m scripts.build_dotnet_runtime verify --output $candidate
& $python -m scripts.build_dotnet_runtime verify --output $second
if ((Get-FileHash "$candidate.zip").Hash -ne (Get-FileHash "$second.zip").Hash) {
    throw 'The independent builds produced different ZIP hashes.'
}
```

The ZIP writer uses a stable member order, timestamps, and attributes. Record the SDK, Windows x64 runtime pack, Python and zlib versions when comparing builds on different machines. SDK outputs and Deflate implementations can vary with tooling. The checked archive includes source and version pins for each external binary input.

## Validate in a clean VM

1. Prepare a supported Windows x64 VM with an ordinary local user. Use a fresh OS image without Python or its Store aliases, a separately installed .NET Runtime or SDK, Visual Studio, Unity, developer tools, or an installed application-specific CRT. Windows PowerShell 5.1 and Windows' own system components are sufficient. Record Windows edition and build and verify the installed applications and local runtime directories before the run.
2. Transfer the ZIP, SHA-256 sidecar, and [PowerShell validation script](../../scripts/Test-DotNetRuntime.ps1) via an offline drive. Disconnect the VM's NIC at the hypervisor and record that it remained disconnected. Compare `Get-FileHash -Algorithm SHA256` for the ZIP to the sidecar before extracting. Copy `pronunciations.example.json` to a separate directory.
3. Use a directory with spaces and Unicode, such as `C:\Qualification\Install Ångström 日本語\Commentary Lab`. Set the standard test user's effective ACL to Read & execute on the entire installation directory. Grant that user write access to a separate working and temporary directory. Log in as the standard user, start 64-bit Windows PowerShell there, and run the following using the actual local paths.

```powershell
powershell.exe -NoProfile -File .\Test-DotNetRuntime.ps1 -Bundle $install -PronunciationDictionary $exampleDictionary -RequireReadOnly
```

4. Preserve the script output and record the restricted environment. The helper uses System32-only PATH, sets the .NET roots to its separate working directory, confirms nine app-local modules, checks WAVs and the voice catalogue, applies the dictionary, fills the queue, cancels queued and active work, verifies a structured error, shuts down, restarts, and drains on stdin closure. Its successful result counts toward clean-machine acceptance only when the VM met all prerequisites.
5. Rehash the installed files against `file-sha256.txt` after the run. Review any new or changed files. For local development, the Python `scripts.validate_runtime` harness also checks package writes, model corruption and absence, malformed dictionaries, exact WAV replay, and process endpoint snapshots. Local OS and network isolation results have their own acceptance scope.
