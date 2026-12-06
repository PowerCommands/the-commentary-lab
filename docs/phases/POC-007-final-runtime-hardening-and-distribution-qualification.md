# POC 07 – Final Runtime Hardening and Distribution Qualification

## 1. Executive summary

POC 07 produces Windows x64 internal candidate `0.1.0-poc.7.1` with protocol v1, a self-contained .NET 10 runtime, signed CPU ONNX Runtime 1.32.0, the Kokoro FP32 graph and all 28 English voices. It hardens the response pipe, bounds asset manifest parsing and audio response memory, and uses ONNX arena reclamation for large phoneme chunks. Two independent builds produced a matching ZIP and file inventory. The developer-machine tests exercised non-admin offline-style operation and app-local dependencies.

The maintainer ended the qualification runs on 2026-12-06 at about 22:24 Stockholm time and removed the four-hour endurance acceptance requirement. The completed one-hour runs used ONNX Runtime 1.23.0. The serviced 1.32.0 build passed the short sustained probe and developer-machine acceptance checks. Its timed one-hour run was interrupted after about 51 minutes and its scheduled CPU profile matrix was cancelled before launch. The archive is suitable for conditional local integration. The public release gates are exact Windows CPU linkage and asset rights, clean Windows acceptance, and maintainer listening approval.

## 2. POC 06 baseline

The starting revision was `ff5bba9e7881c0dec292dd9fc2064bf32449b571`. The POC 06 reference ZIP and 252-file inventory were reverified against SHA-256 `111005f3d15a395b7bf9b3d50f9b4491a2f0999319bab787d36dd7aa911067e2`. A 60-second baseline smoke passed. The one-hour POC 06 rerun began with that preserved bundle and the original harness before POC 07 changed the worker source. The original archive remains under `output/distribution/poc-06/`. [POC 06 report](POC-006-native-runtime-qualification-and-release-readiness.md) · [POC 06 benchmark](../benchmarks/2026-12-06-kokoro-native-runtime-qualification.md)

| Metric | POC 05 historical | POC 06 historical | POC 07 |
|---|---:|---:|---:|
| Runtime | Self-contained .NET 10 | Self-contained .NET 10 | Self-contained .NET 10.0.15 |
| Model and provider | FP32 CPU | FP32 CPU | FP32 CPU |
| ONNX Runtime CPU | 1.23.0 | 1.23.0 | 1.32.0 |
| Voices / protocol | 28 / v1 | 28 / v1 | 28 / v1 |
| Balanced startup, median | 1.18 s | 1.15 s | 1.261 s on the 1.23.0 comparison build. Unverified on 1.32.0. |
| Balanced ready working set, median | 386.2 MiB | 389.6 MiB | 394.5 MiB on the 1.23.0 comparison build. Unverified on 1.32.0. |
| Balanced warm short / medium / long | 0.72 / 3.95 / 12.83 s | 0.69 / 3.72 / 12.14 s | 0.840 / 4.838 / 17.156 s on 1.23.0. The 1.32.0 paired probe had two samples per length. |
| ZIP / extracted | 346.09 / 426.52 MiB | 346.10 / 426.55 MiB | 347.90 / 432.92 MiB |
| Sustained interval | 1,800 s | 3,600 s | 3,600.069 s complete on 1.23.0. The 1.32.0 hour was stopped at 3,098.974 s. |
| Sustained successful syntheses / unexpected failures | 515 / 0 | 515 / 0 | 515 / 0 for the completed 1.23.0 hour. The interrupted 1.32.0 hour returned 448 WAVs before the stop. |
| Peak sustained working set | 1,494.26 MiB | 1,519.04 MiB | 1,354.19 MiB on the 1.23.0 hour. The interrupted 1.32.0 hour reached 1,294.32 MiB. |
| Second-half resident growth | — | 67.34 MiB | −76.19 MiB on the completed 1.23.0 hour. Unverified for the serviced 1.32.0 build. |
| Python exact-input waveform parity | 62/62 | 88/88 | 0/96, equal durations in all 96 |

Historical POC 05 and POC 06 corpus and workload sizes differ. The paired POC 06 rerun uses the original sustained recipe. [POC 05 benchmark](../benchmarks/2026-12-06-kokoro-dotnet-runtime.md) · [Paired POC 07 measurements](../benchmarks/2026-12-06-kokoro-final-runtime-qualification.md)

## 3. Work performed

- Updated the worker's launch and session settings, asset verification, protocol writing and process lifecycle. Added focused offline tests for manifest paths and segmented Base64 output. [Native source](../../src/runtime-dotnet/) · [Offline tests](../../tests/runtime-dotnet/)
- Updated the archive build and verification, CPU matrix, allocation probes, audio comparison, isolation harness and PowerShell clean-machine procedure. Added CycloneDX SBOM generation. [Scripts](../../scripts/)
- Updated the C# host example and repository guides. Added the dependency assessment, application and Unity integration guide, and two benchmark reports. Preserved prior reports, binaries and reference checks. No tracked files were deleted. [C# example](../../examples/runtime-csharp/README.md) · [Dependency assessment](../architecture/runtime-dependency-assessment.md) · [Memory investigation](../benchmarks/2026-12-06-native-runtime-memory-investigation.md)

## 4. Technical decisions and rationale

The worker keeps the FP32 CPU pipeline and a single persistent session. The default allocator policy reclaims unused ONNX arena regions after chunks of at least 250 phones. The direct allocation probe returned more memory after inference and took substantially longer. The request-size arena growth experiment retained more memory than the standard arena. The runtime keeps the standard reuse path for shorter requests. The hardware profiles continue to control CPU thread counts and spinning independently of allocator policy. The POC 07 build with ONNX Runtime 1.23.0 isolates worker changes. The serviced 1.32.0 build uses the same worker logic and was selected for its signed packages, retrievable source revision and pinned Eigen source. [Memory probe evidence](../benchmarks/2026-12-06-native-runtime-memory-investigation.md#allocator-comparisons)

## 5. Memory investigation findings

The same-binary allocator probe changed final private commit by about 1,045 MiB while managed allocation at the final checkpoint was effectively identical. This ties most of the measured retention to the native CPU arena. Gains from the selected policy vary with chunk shape and which arena regions remain live. Estimated managed live bytes and last-GC heap and commit are tracked separately from Windows current private bytes. Managed retention includes lazy voice packs and transient audio and serialization allocations. Independent EventPipe and Windows virtual-address measurements support the interpretation. [Memory ownership, metrics and instruments](../benchmarks/2026-12-06-native-runtime-memory-investigation.md)

## 6. Sustained operation results

| Run | Status | Elapsed or last recorded checkpoint | Completed WAVs | Scope |
|---|---|---:|---:|---|
| POC 06 matched hour | Passed | 3,600.205 s | 515 | Original four-voice workload, five queue controls and graceful shutdown |
| POC 07 1.23.0 matched hour | Passed | 3,600.069 s | 515 | Same workload, all controls and graceful shutdown |
| POC 07 1.32.0 short mixed probe | Passed | 180.097 s | 33 | All 28 voices, a queue control and graceful shutdown |
| POC 07 1.23.0 mixed endurance | Interrupted | 5,215.697 s | 754 | All 28 voices and eight queue controls |
| POC 07 1.32.0 matched hour | Interrupted | 3,098.974 s | 448 | Four voices and five queue controls |
| POC 07 1.32.0 mixed endurance | Interrupted | 3,098.924 s | 445 | All 28 voices and five queue controls |

Two serviced-run logs record an in-flight reply error when the worker was forcibly stopped. Neither log showed an unexpected failure before that stop. These runs did not reach their target duration or final idle and graceful shutdown checks. Shutdown and restart passed in the short probe and separate isolation exercises. All timed checkpoints, including the stop-related errors, were preserved. The four-hour runs are no longer acceptance requirements. [Raw output locations and measurements](../benchmarks/2026-12-06-kokoro-final-runtime-qualification.md#interrupted-checkpoints)

## 7. Dependency and security assessment

Microsoft's serviced Windows x64 SDK 10.0.404 replaced 10.0.201 for building. The payload's .NET runtime remains 10.0.15, the latest .NET 10 security patch at review. The SDK ZIP matched Microsoft's published SHA-512. NuGet author and repository signatures verified over the exact ONNX 1.23.0 and 1.32.0, Tensors and runtime packages with network access. The transitive NuGet advisory checks reported no matches. The package builder independently matches each deployed NuGet DLL to its pinned package member.

Both signed 1.32.0 packages advertise commit `fab30a46491a40f5e4c968b80e8a59acbbb91b53`. The original GitHub repository and tag returned HTTP 404. GitHub's exact commit search located a public mirror, and GitHub verified the commit signature and exact source tree. The downloaded source archive and exact Eigen source were verified. The pinned Eigen URL initially returned an empty payload, and the equivalent codeload endpoint matched the source's CMake hash. The mirrored CPU provider build includes Eigen headers, and both the default CMake and vcpkg routes name the same two upstream Eigen patches. The patches are available inside the exact ONNX Runtime source archive. Microsoft's advertised Windows CPU build record did not return usable public metadata. The signed package's source revision is available. The full linked-component inventory and any build-specific overrides remain open. [Dependency evidence and sources](../architecture/runtime-dependency-assessment.md)

The GitLab Eigen 5.0.1 tag tarball also matched the vcpkg recipe's SHA-512. The ONNX source archive contains `cmake/patches/eigen/s390x-build-werror.patch` and `cmake/patches/eigen/sse2-pcmp-lt-int64-sign.patch`. The original artifacts and digest evidence are under `output/poc-07-inputs/onnx-review/` and `output/benchmarks/poc-07/`. The pristine pinned Eigen source and upstream patches are available for a corresponding-source offer if needed. [Eigen tag archive](https://gitlab.com/libeigen/eigen/-/archive/5.0.1/eigen-5.0.1.tar.gz) · [ONNX vcpkg recipe](https://github.com/mlilabs/onnxruntime/blob/fab30a46491a40f5e4c968b80e8a59acbbb91b53/cmake/vcpkg-ports/eigen3/portfile.cmake)

## 8. Licensing and redistribution assessment

The original project source remains Apache-2.0 and retains Copyright 2027 PowerCommands. The archive separates original and third-party notices and supplies a CycloneDX inventory of deployed components. It records exact ONNX and Eigen source locations and digests. The Windows CPU binary still needs full linked-component provenance and any build-specific patches for applicable MPL-covered files. The original sources of all four Misaki dictionaries, lineage of compiled eSpeak-related material, applicable voice permissions and the distributor's CRT entitlement remain open. The publisher's Kokoro licenses and credits, uccharan data and code notices, Microsoft terms and package notices remain intact. [Component grants](../../THIRD_PARTY_NOTICES.md#poc-07-internal-technical-integration-candidate) · [Exact dependency assessment](../architecture/runtime-dependency-assessment.md)

## 9. Distribution size analysis

| Component | Extracted MiB | Deflate payload MiB |
|---|---:|---:|
| Kokoro FP32 graph | 310.452 | 287.578 |
| 28 raw voice packs | 13.945 | 12.813 |
| Tokenizer | 0.003 | 0.001 |
| ONNX Runtime and managed inference dependencies | 20.302 | 7.078 |
| Self-contained .NET runtime | 76.597 | 33.984 |
| uccharan frontend and embedded dictionaries | 9.448 | 5.838 |
| App-local Visual C++ DLLs | 0.732 | 0.277 |
| Worker executable, assembly and configuration | 0.253 | 0.101 |
| Documentation, notices, SBOM and inventories | 1.186 | 0.195 |
| ZIP member headers and central directory | — | 0.032 |
| **Total** | **432.920** | **347.898** |

The graph accounts for about 83% of ZIP bytes. The serviced ONNX dependencies increased the archive about 1.77 MiB over the 1.23.0 comparison build. Deflate level 9 on the exact candidate contents produced 364,648,787 bytes, 148,260 bytes smaller than level 6 (0.041%). The level 9 ZIP passed member CRC verification. Level 6 remains the build setting. `output/benchmarks/poc-07/distribution-size-final.json` records ZIP member sizes and the compression probe.

The shipped frontend combines the code, English dictionaries, and other embedded linguistic data in one DLL. An English-only rebuild that retained both Kokoro accents would require upstream source inventory, feature and registry changes, and pronunciation requalification. Its size saving would be less than the whole DLL's 5.84 MiB compressed contribution. Removing the Kokoro dictionaries would change the frontend's output and remains a separate qualification. The existing build excludes import libraries, PDBs, crash dumps, Python and development tools. .NET trimming would require resolving dynamic dependency and JSON serialization paths. Single-file publication would change how native libraries are placed or extracted. The candidate keeps the complete tested runtime pack and standard Windows ZIP extraction.

## 10. Audio quality comparison

The comparison build with ONNX Runtime 1.23.0 has 96 cases across the four priority voices and 504 WAVs at `output/audio/poc-07/index.html`. It matched POC 06 byte for byte on all 96 natural-text cases, 96 explicit-phoneme replays and 12 dictionary cases. It matched Python on all 96 explicit-phoneme replays with zero PCM sample differences, zero maximum and RMS error, and equal durations. Natural text matched Python in 72 of 96 pairs, with timing differences of −0.150 to +2.125 seconds across the whole corpus. The preserved POC 06 natural waveforms show the same differences from Python. Natural comparison takes reached a PCM rail in three samples total.

The serviced candidate's corpus is in `output/audio/poc-07-onnx-1.32/`. All 504 WAVs passed format and checksum checks and loaded in Windows SoundPlayer. All POC 06 paired durations matched on natural text, explicit phonemes and the example dictionary. The phoneme chunks were preserved. Waveform differences persisted at every graph optimization level in the targeted medium probe. The slower presets did not recover the earlier waveform.

| Serviced candidate comparison | Equal-duration cases | Changed samples | Maximum error (LSB) | Median RMS error (LSB) | SNR min / median / max (dB) |
|---|---:|---:|---:|---:|---:|
| Python exact inputs and POC 06 explicit replays | 96/96 | 9,913,946 | 8,093 | 133.70 | 20.45 / 25.34 / 32.61 |
| POC 06 natural text | 96/96 | 10,262,643 | 8,093 | 135.42 | 20.45 / 25.39 / 31.30 |
| POC 06 application dictionary | 12/12 | 1,176,135 | 8,267 | 133.00 | 21.58 / 25.59 / 28.87 |

Natural and exact-input rail counts declined from three to one over each 96-case cohort. The largest per-take change in quiet-window count was two 10 ms windows using the comparison script's −50 dBFS RMS threshold. Configured dictionary tracks had zero rail samples on both builds and varied by at most one quiet window. The 1.32.0 candidate passed the same four-voice rate, pause and fade checks. Natural Python pairs still include the frontend's earlier timing differences. The blind page randomizes the differing POC 06 and 1.32.0 pairs. Maintainer listening remains pending. [Listening harness](../../scripts/dotnet_review.py)

## 11. Performance comparison

Balanced remains the initial interactive profile based on the completed 1.23.0 profile and host measurements. The 1.32.0 paired probe used one Balanced worker per version and two samples per input length. It recorded medians of 1.099 / 5.535 / 17.790 s for short, medium and long input, versus 1.099 / 4.873 / 21.501 s for the 1.23.0 build. The 13.6% increase on medium text warrants checking that workload on the target host. The scheduled 1.32.0 all-profile matrix, synthetic host trials and fixed-affinity dependency comparison were cancelled before launch. The existing results leave serviced-profile tail latency, idle CPU, contention and comparative throughput unverified. [Profile and host benchmark](../benchmarks/2026-12-06-kokoro-final-runtime-qualification.md)

## 12. Clean-machine validation

On the development machine an ordinary user ran from a read-only spaced Unicode install with a separate current directory, System32-only PATH and altered .NET root variables. The PowerShell script verified the before/after 255-file inventory, all 28 voice WAVs, short/medium/long speech and expression, application dictionary, nine app-local modules, queue and cancellation, graceful shutdown, EOF, stdout-only loss and missing/corrupt models. The Python harness also confirmed empty process endpoint and child-process snapshots, exact phoneme replay and recovery from unexpected process termination. The checks verify live snapshots and can miss transient activity.

Host Hyper-V inventory returned access denied in the sandbox and with host access. Windows Sandbox was unavailable. Clean-machine acceptance remains pending on a disconnected Windows x64 image without installed development runtimes or CRT. [Standalone clean-VM procedure](../architecture/windows-distribution.md#validate-in-a-clean-vm) · [PowerShell script](../../scripts/Test-DotNetRuntime.ps1)

## 13. Runtime and protocol hardening

Protocol v1 retains its readiness messages, unique host IDs, bounded lines, text and segments, four waiting requests, audio format and terminal responses. A Windows pipe wrapper surfaces output disconnection even with stdin open. The command reader can remain blocked during process exit while the synthesis thread finishes and disposes resources. WAV JSON output is streamed in bounded Base64 segments. Invalid UTF-8 and malformed lines leave the worker available for a valid follow-up.

Startup rejects malformed, oversized and invalid UTF-8 manifests, Windows device paths, traversal, and model roots, manifests or entries that are reparse points. It verifies all listed asset digests. Native library search defaults restrict lookup to the application and System32 after the .NET host has started. Install directories, ancestors, launch environment and alternate model roots remain host-controlled trust inputs. The worker explicitly disables ONNX Runtime telemetry. [Protocol and trust requirements](../architecture/runtime-protocol.md)

## 14. Application and Unity integration readiness

The C# sample starts the worker asynchronously, validates readiness and sample rate, drains both output streams, correlates replies and cancels stale work. It ran against the candidate and the Python FP32 reference. The Unity guide describes protected local bundling, background process I/O, backpressure, latency budgeting, PCM conversion, main-thread clip creation and graceful failure. The runtime is application-independent. [C# example](../../examples/runtime-csharp/README.md) · [Unity guidance](../architecture/windows-host-integration.md)

## 15. Distribution contents and reproducibility

The serviced candidate is `output/distribution/poc-07/commentary-lab-0.1.0-poc.7.1-win-x64-internal.zip`. Its sibling SHA-256 sidecar and extracted `file-sha256.txt` cover 255 manifests, documents and runtime files plus the inventory itself in the ZIP. The distribution is Python-free. The SBOM passed the official CycloneDX 1.6 JSON schema and 229 SBOM file hashes matched. These include all 226 installed DLLs, executable, graph and voice binaries, plus the tokenizer and runtime configuration. The earlier `0.1.0-poc.7` archive carries the preserved 1.23.0 comparison build.

Two independent rebuilds using source HEAD `ff5bba9e7881c0dec292dd9fc2064bf32449b571` plus the POC 07 working-tree changes, SDK 10.0.404, Python 3.10.6 and zlib 1.2.12 produced the following identical hashes. The manifest records the worker source hashes and toolchain. Each build recompiled the worker and independently verified every ZIP member against its extracted inventory.

| Artifact | SHA-256 |
|---|---|
| ZIP | `210b60ddf524736de2d95f3d755c37cdb5d0ea40b7a69cd1a0de697f719f3e97` |
| File inventory | `47954c6f9ee1e5a2c59420d1a8aaa6cf8770a71e60a6429e82a516ec70444d89` |
| Worker assembly | `06fe6e9d6c23e2d7cc30dab5300efb4944a0ad54d167a8eea5605152cda56e41` |

[Build and input verification](../architecture/windows-distribution.md#reproduce-the-build)

The serviced sustained runs launched from the versioned 1.32.0 archive. The focused 1.32.0 probe and the final extracted directory matched across all 229 SBOM file hashes, including the worker assembly, runtime libraries and assets. `output/benchmarks/poc-07/onnx-1.32-probe-equivalence.json` records the match.

## 16. Automated regression results

The commands use the project's `.venv\Scripts\python.exe` as `python`. Define `$candidate`, `$control` and `$baseline` using the [benchmark procedure](../benchmarks/2026-12-06-kokoro-final-runtime-qualification.md#reproduce), `$reference = 'output/distribution/commentary-lab-win-x64-poc04-final'`, and `$dictionary = 'examples/runtime-csharp/pronunciations.json'`.

| Command or procedure | Observed outcome |
|---|---|
| `python scripts/download_kokoro.py --verify-only` | All 30 pinned model assets verified. |
| `python -m unittest discover -s tests -v`, `python -m pip check`, `python -m compileall -q src scripts tests` | All 20 offline unit tests, dependency validation and Python syntax checks passed. |
| From `src/runtime-dotnet`, `dotnet run --project ../../tests/runtime-dotnet/RuntimeTests.csproj --artifacts-path $isolatedArtifacts -p:NuGetAudit=false` | All ten offline native checks passed with SDK 10.0.404. An initial manifest test exposed a path-validation order issue. It was corrected and the tests were rebuilt in a fresh artifacts directory after the failed executable retained a Windows file lock. |
| `python -m scripts.validate_runtime --archive "$candidate.zip" --output output/benchmarks/poc-07/isolation-final.json --pronunciation-dictionary $dictionary --worker-arg=--cpu-profile --worker-arg=balanced` and `python -m scripts.validate_runtime --archive "$reference.zip" --output output/benchmarks/poc-07/isolation-python.json` | Both passed. The native run also rejected oversized, malformed, traversal, device and reparse manifest cases, and detected and recovered from worker loss. |
| `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File scripts/Test-DotNetRuntime.ps1 -Bundle $isolatedInstall -RequireReadOnly` | Passed on the read-only local isolation copy. Initial script parsing and default PowerShell execution policy failures were resolved with script corrections and a process-scoped RemoteSigned invocation. |
| `dotnet build examples/runtime-csharp/RuntimeExample.csproj --nologo -p:NuGetAudit=false` and `dotnet run --no-build --project examples/runtime-csharp/RuntimeExample.csproj -- $candidate output/audio/poc-07-csharp-final.wav $dictionary` | Built without warnings or errors. The serviced candidate returned 230,444 WAV bytes. Repeating against `$reference` with two arguments returned 134,444 WAV bytes. |
| `python -m scripts.dotnet_review samples --dotnet-bundle $control --baseline-dotnet-bundle $baseline --baseline-phase 6 --python-bundle $reference --pronunciation-dictionary $dictionary --output output/audio/poc-07`, then `python -m scripts.dotnet_review verify --output output/audio/poc-07` and `python -m scripts.dotnet_review controls --dotnet-bundle $control --output output/audio/poc-07` | The 1.23.0 comparison verified 504 WAVs and both local pages. Four-voice rate, fade and pause checks passed. Windows `Media.SoundPlayer.Load()` independently loaded all 504 recordings. |
| Same three listening commands with `--dotnet-bundle output/distribution/poc-07-ort132-probe` and `--output output/audio/poc-07-onnx-1.32` | The serviced build verified 504 WAVs, both local pages and four-voice rate, fade and pause checks. Windows `Media.SoundPlayer.Load()` loaded all 504 recordings. The probe and the final extracted candidate matched across all 229 SBOM runtime and asset file hashes. |
| `dotnet nuget verify --all` on the pinned NuGet payloads, `Get-AuthenticodeSignature output/poc-03-inputs/vc_redist.x64.exe`, and `Get-FileHash output/poc-03-inputs/uccharan-c-1.2.1-windows-x64.zip` | Microsoft author and repository signatures verified with network access and the uccharan release digest matched. The initial offline NuGet signature check reported certificate revocation lookup warnings. |
| From `src/runtime-dotnet`, `dotnet list CommentaryWorker.csproj package --vulnerable --include-transitive --source https://api.nuget.org/v3/index.json` | The network-enabled check found no matching NuGet advisory. |
| Two final builds and verifies in the [distribution procedure](../architecture/windows-distribution.md#reproduce-the-build) | Identical ZIP and inventory hashes. Each build verified 255 distribution files and all ZIP members. A preliminary document-link pass read a phoneme example as a link. The final packager skips code blocks and preserves those examples. |
| Matched-hour, mixed endurance and profile procedures in the [benchmark report](../benchmarks/2026-12-06-kokoro-final-runtime-qualification.md) | Both 1.23.0 matched hours and both 1.23.0 profile measurements completed. The 1.32.0 short mixed probe passed. The two endurance runs and the serviced matched hour were interrupted at maintainer direction. The queued 1.32.0 profile and affinity benchmarks did not start. No qualification processes remained after the stop. |

## 17. Known limitations

- Only English Kokoro FP32 synthesis is offered, with American and British pronunciation and 28 voice IDs. The pronunciation dictionary helps with regional and application-specific names. Listen to the surrounding stress and timing when adding overrides.
- The worker returns a complete WAV. Active cancellation latency can include the current native chunk. Hosts should apply queue backpressure and keep pipe and audio handling off UI and audio callback threads.
- Native allocator and resident memory depend on time and input shape. The observed sustained bounds apply to the measured workloads, build and machine.
- The serviced candidate lacks a completed one-hour measurement and a repeated all-profile host comparison. The interrupted data describe observed behavior through the last checkpoint.

## 18. Outstanding acceptance gates

1. Establish exact Windows CPU linked-component and build-specific source correspondence for ONNX 1.32.0, including source and notices for any applicable MPL-covered files.
2. Resolve original Misaki dictionary and embedded rule provenance, document any applicable source and attribution obligations, confirm voice and CRT permissions, and complete the SBOM's native composition.
3. Pass the clean Windows x64 VM run on a disconnected ordinary user environment and obtain maintainer listening approval of the final four-voice corpus.

## 19. Final qualification decisions

**Technical Integration Readiness — CONDITIONAL GO.** Use `0.1.0-poc.7.1` for local, controlled integration with a single Balanced worker. The package is reproducible and Python-free, all 28 voices rendered, and application pronunciation, expression, queue handling and lifecycle checks passed. Before relying on it for timing-sensitive playback, confirm the waveform changes by listening and check latency and frame pacing on the actual host, especially for medium-length speech. For a local comparison that requires exact POC 06 waveforms, retain `0.1.0-poc.7` as the 1.23.0 reference.

**Public Redistribution Readiness — NO-GO.** The exact linked-component inventory, asset rights, Microsoft CRT entitlement, clean-machine validation and maintainer listening approval remain open. Keep the candidate local. For the next integration review, start with the C# host contract and the blind corpus. Use the clean-VM procedure and resolve the documented upstream rights before reconsidering redistribution.
