# Windows x64 native distribution

The versioned POC 07 ZIP is an internal technical integration candidate. It contains a self-contained .NET 10 console worker, the CPU inference libraries, the English frontend, Kokoro FP32 and 28 voice packs. Keep the candidate local pending the public acceptance decision. [POC 07 report](../phases/POC-007-final-runtime-hardening-and-distribution-qualification.md) · [Dependency and redistribution assessment](runtime-dependency-assessment.md)

## Installed files

| Path | Purpose |
|---|---|
| `CommentaryWorker.exe`, `CommentaryWorker.dll`, `CommentaryWorker.*.json` | Worker, application assembly, and .NET dependency and runtime configuration |
| `*.dll` in the root | App-local .NET, ONNX Runtime, uccharan, and Microsoft C++ libraries |
| `models/onnx/model.onnx`, `models/tokenizer.json`, `models/voices/*.bin` | Pinned graph, vocabulary, and voices |
| `kokoro-sha256.txt` | Startup model asset checksum manifest |
| `runtime-manifest.json`, `file-sha256.txt` | Worker and protocol versions, build tools, source revision and hashes, plus SHA-256 for every installed file except the inventory itself |
| `software-bill-of-materials.cdx.json`, `DEPENDENCY-ASSESSMENT.md` | CycloneDX component and file inventory plus source and redistribution assessment |
| `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`, `licenses/` | Project and upstream terms and credits |
| `PROTOCOL.md`, `DISTRIBUTION.md`, `HOST-INTEGRATION.md`, `pronunciations.example.json` | Integration contract, distribution guide, application and Unity guidance, and opt-in dictionary example |

Use the ZIP's SHA-256 sidecar to check transfer integrity. The host should trust the source of the ZIP and sidecar, install the entire folder as a unit, and restrict writes to the executable, libraries, manifests, and model files. The worker verifies its model assets at startup. The packaging verifier independently checks the complete folder and each ZIP member. The installed worker needs no Python, system .NET, SDK, package manager, elevated token, runtime download, or writable installation folder. Windows supplies its system libraries, including the Universal CRT. Application audio buffers and user configuration belong outside the install directory.

## Reproduce the build

Use Windows x64 .NET SDK 10.0.404, runtime pack 10.0.15 and Windows x64 Python 3.10 with the [local development inputs](../../README.md#poc-05-python-free-windows-worker). Put the vetted SDK first on the build shell's PATH. The portable SDK ZIP SHA-512 is `330ddd2665b43cd2e428216a0d8ea1ac7bb19b5434fdc530e62010dc3b52823a620bf95489d628e1ed6f5122401793ee4887cca4a019122361a1231497f632ee`. Microsoft publishes this hash in the 10.0.15 release metadata. Run the build twice from the repository root at distinct fresh paths. An explicit `fetch` can populate the dependency cache before an offline build. Preserve the POC 05 and POC 06 archives at their original paths. [SDK download](https://dotnet.microsoft.com/en-us/download/dotnet/thank-you/sdk-10.0.404-windows-x64-binaries-zip) · [Release metadata](https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/10.0/releases.json)

```powershell
$python = '.\.venv\Scripts\python.exe'
$candidate = 'output/distribution/poc-07/commentary-lab-0.1.0-poc.7.1-win-x64-internal'
$second = 'output/distribution/reproduction/poc-07/commentary-lab-0.1.0-poc.7.1-win-x64-internal'
& $python scripts/download_kokoro.py --verify-only
& $python -m scripts.build_dotnet_runtime build --output $candidate
& $python -m scripts.build_dotnet_runtime build --output $second
& $python -m scripts.build_dotnet_runtime verify --output $candidate
& $python -m scripts.build_dotnet_runtime verify --output $second
if ((Get-FileHash "$candidate.zip").Hash -ne (Get-FileHash "$second.zip").Hash) {
    throw 'The independent builds produced different ZIP hashes.'
}
if ((Get-FileHash "$candidate/file-sha256.txt").Hash -ne (Get-FileHash "$second/file-sha256.txt").Hash) {
    throw 'The independent builds produced different file inventories.'
}
```

The ZIP writer uses Deflate at level 6 with stable member order, timestamps and attributes. Reproduce the original Git HEAD and exact worker working-tree files listed in `runtime-manifest.json`, plus the packing code, integration materials and notices from the same qualification changeset. Build from the same line-ending policy, SDK, runtime pack, Python and zlib versions. Git HEAD can enter the assembly informational version, and tooling differences can change the ZIP hash. The build hashes the pinned package archives and compares the published DLLs byte for byte with their package payloads before adding app-local CRT and frontend binaries.

## Validate in a clean VM

1. Prepare a supported Windows x64 VM with an ordinary local user. Use a fresh OS image without Python or its Store aliases, a separately installed .NET Runtime or SDK, Visual Studio, Unity, developer tools, or an installed application-specific CRT. Windows PowerShell 5.1 and Windows' own system components are sufficient. Record Windows edition and build and verify the installed applications and local runtime directories before the run.
2. Transfer the ZIP, SHA-256 sidecar, and [PowerShell validation script](../../scripts/Test-DotNetRuntime.ps1) via an offline drive. Disconnect the VM's NIC at the hypervisor and record that it remained disconnected. Compare `Get-FileHash -Algorithm SHA256` for the ZIP to the sidecar before extracting. Copy `pronunciations.example.json` to a separate directory.
3. Use a directory with spaces and Unicode, such as `C:\Qualification\Install Ångström 日本語\Commentary Lab`. Set the standard test user's effective ACL to Read & execute on the entire installation directory. Grant that user write access to a separate working and temporary directory. Log in as the standard user, start 64-bit Windows PowerShell there, and run the following using the actual local paths.

```powershell
powershell.exe -NoProfile -File .\Test-DotNetRuntime.ps1 -Bundle $install -PronunciationDictionary $exampleDictionary -RequireReadOnly
```

4. Preserve the script output and record the restricted environment. The helper uses System32-only PATH and a separate temporary working directory. It verifies nine app-local modules and WAVs from all 28 voices, exercises short, medium, long, expressive and configured speech, checks queue saturation, cancellation, graceful shutdown, restart, EOF and response-pipe loss, and verifies that missing or corrupt models produce startup errors. Its successful result counts toward clean-machine acceptance only when the VM met all prerequisites.
5. Record whether any unexplained child processes or network connections occurred. The script checks live endpoint snapshots and hashes the installed files before and after the run. Use the VM's process monitoring capability throughout the run if available. The NIC must remain disconnected because endpoint snapshots can miss transient attempts. In local development, `scripts.validate_runtime` also tests invalid UTF-8, bounded framing, malformed manifests and dictionaries, exact WAV replay and host recovery after worker termination.
