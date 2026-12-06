# POC 05 – Python-Free Native .NET Runtime

## 1. Executive summary

The self-contained Windows x64 .NET 10 worker exposes protocol v1 and runs Kokoro-82M FP32 directly through the ONNX Runtime .NET API. It supports the existing 28 voice packs, US and British English, delivery profiles, explicit pronunciation overrides, and 24 kHz mono PCM16 WAV. Local isolation verified successful use of bundled CoreCLR, ONNX Runtime, the English frontend and the Visual C++ libraries from a read-only Unicode installation. The existing Python FP32 worker remains the reference.

**CONDITIONAL GO.** The worker reproduced all 62 matched-input WAVs and 50 of 62 natural-text WAVs. It completed 515 syntheses in a 30-minute run with no unexpected failures. Targeted review of names and normalization, maintainer listening, an offline clean-machine run, and the redistribution review remain adoption gates.

## 2. Initial state

POC 01 established Kokoro FP32 on CPU. POC 02 captured the expression and pronunciation corpus and selected `am_michael` and `bm_george` as primary candidates, with `bf_emma` and `af_heart` for comparison. POC 03 added the standalone Python worker, JSON Lines contract and C# host. POC 04 added CPU session profiles and measured alternative models, resource use and host contention. The comparison uses the trimmed POC 04 FP32 Windows x64 bundle, ONNX Runtime 1.23.0, Misaki 0.9.4, spaCy 3.8.11, and the 3.8.0 English tagger. Python uses its dictionary-only frontend for this reference. [POC 01](POC-001-local-speech-synthesis-with-kokoro-82m.md), [POC 02](POC-002-voice-expression-and-emotional-variation.md), [POC 03](POC-003-standalone-runtime-and-distribution.md), [POC 04](POC-004-model-optimization-and-runtime-performance.md).

## 3. Work performed

- Added the [C# worker and pins](../../src/runtime-dotnet/), [C# unit tests](../../tests/runtime-dotnet/), [ZIP builder](../../scripts/build_dotnet_runtime.py), [PowerShell smoke check](../../scripts/Test-DotNetRuntime.ps1), [matched audio review](../../scripts/dotnet_review.py), and [.NET comparison benchmark](../../scripts/benchmark_dotnet_runtime.py).
- Updated the [C# host](../../examples/runtime-csharp/Program.cs), [runtime test client](../../scripts/runtime_client.py), [standalone isolation](../../scripts/validate_runtime.py), and [sustained run harness](../../scripts/runtime_stability.py) to exercise either bundle.
- Updated the [README](../../README.md), [architecture](../architecture/overview.md), [protocol](../architecture/runtime-protocol.md), [changelog](../../CHANGELOG.md), [output guide](../../output/README.md), [third-party notices](../../THIRD_PARTY_NOTICES.md), [NOTICE](../../NOTICE), and the report indexes. Generated ZIPs, inventories, audio and raw measurements remain under ignored `output/`.

## 4. Decisions

### Evaluated alternatives

| Candidate | Compatibility, footprint, and commercial distribution assessment |
|---|---|
| Direct ONNX Runtime .NET API | Microsoft's maintained C# binding exposes CPU session options and direct typed tensors for the existing verified model. It preserves control over the model inputs, host queue, timing, and WAV assembly. Native and managed NuGet packages are MIT with separate third-party notices and app-local CRT requirements. The benchmark measures the selected configuration. [C# API](https://onnxruntime.ai/docs/get-started/with-csharp.html), [pinned package](https://www.nuget.org/packages/Microsoft.ML.OnnxRuntime/1.23.0). |
| KokoroSharp | The MIT C# inference engine already supports Kokoro, voice packs, scheduling and streaming. It adds a second audio/scheduling API and a phonemizer dependency for a phase that only needs the existing FP32 graph and v1 worker. Its package-level terms still require a downstream dependency review. No independent quality or latency measurements were taken. [KokoroSharp](https://github.com/Lyrcaxis/KokoroSharp). |
| MisakiSharp 2.2.0 | The managed port advertises an English POS perceptron distilled from the spaCy tagger, US and British lexicons, and strong upstream Misaki parity on its own fixtures. The 69,280,086-byte NuGet archive includes several unrelated languages and shares a binary with logic attributed to LGPL num2words and GPL phonemizer behavior in its notice. Evaluation stopped at API, size, and provenance review. A verified English-only build and clarification of derived code obligations would be needed. [Package](https://www.nuget.org/packages/MisakiSharp/2.2.0), [upstream NOTICE](https://github.com/Lyrcaxis/MisakiSharp/blob/main/NOTICE). |
| uccharan C ABI 1.2.1 | One 9,907,200-byte Windows x64 DLL. Kokoro mode uses both embedded Misaki-derived English dictionaries and a native implementation without spaCy. It has its own normalization, context logic and unknown-word fallback, with active releases at evaluation time. This is the selected local candidate. Redistribution depends on the review below. [Pinned C ABI release](https://github.com/cB-Sigma/uccharan/releases/tag/v1.2.1), [Kokoro frontend source](https://github.com/cB-Sigma/uccharan/blob/v1.2.1/crates/uccharan/src/kokoro.rs). |
| misaki-rs | The MIT Rust port targets Misaki 0.9.4 and advertises a POS-aware US and British frontend with eSpeak disabled at build time as an option. It would require an additional native build or interoperability layer. Its documented eSpeak-derived dictionary expansion shares a provenance question. Upstream parity claims were considered as research. No independent Windows performance or quality runs were performed. [misaki-rs](https://github.com/MicheleYin/misaki-rs). |
| CMUdict-based managed G2P and Flite | SpawnDev.Phonemizer offers managed English IPA with CMUdict and an MIT implementation. Flite offers a mature permissive native US English frontend. Both need Kokoro symbol qualification and separately validated British vocabulary and context rules. No comparative runtime measurements were taken. [SpawnDev](https://www.spawndev.com/products/phonemizer), [Flite](https://github.com/festvox/flite), [CMUdict](https://github.com/cmusphinx/cmudict). |
| eSpeak NG and sherpa-onnx | eSpeak NG offers US and British phonemization and broad coverage. sherpa-onnx already integrates Kokoro with native inference. The eSpeak engine is GPL-3.0-or-later and departs from the dictionary-only Python reference. No eSpeak engine or GPL phonemizer was used or added. [eSpeak terms](https://github.com/espeak-ng/espeak-ng#license-information), [sherpa-onnx Kokoro](https://k2-fsa.github.io/sherpa/onnx/tts/pretrained_models/kokoro.html). |

### Worker and package

The host redirects stdin, stdout, and stderr to one Windows x64 process. The worker verifies the FP32 graph, tokenizer and installed voices before loading a persistent CPU session. The bounded reader validates requests while one synthesis thread processes a four-waiting-job FIFO. Health, voice discovery, ID correlation, graceful shutdown, and queued and active cancellation follow v1. The native call finishes before active cancellation reaches its terminal response.

The uccharan C ABI returns Kokoro English phonemes. The adapter applies literal `[word](/IPA/)` overrides, filters to the pinned vocabulary, and prefers sentence boundaries when splitting over 400 phones. Each chunk uses a leading and trailing zero and one style row indexed by its phoneme count minus one. The worker uses one float speed value per inference and reuses local voice packs once read. PCM encoding uses ties-to-even rounding and clipping. The expression layer applies joins, exact pause frames, fades, and segment speeds. The .NET-only `phoneme_chunks` field isolates inference from phonemization using the same API and WAV path.

The package uses self-contained .NET 10 folder publishing with pinned SDK and runtime versions. The app host loads app-local CoreCLR and native libraries. Folder publishing preserves read-only execution and allows direct native dependency inspection. Native AOT was outside the measured matrix. The worker exposes the four POC 04 CPU configurations and individual ONNX scheduling options.

### Security and licensing

The process treats request data as text and bounds line size, segment count, text length, speed, pauses, and fades. It rejects manifest traversal, asset reparse points, missing files and checksum mismatches. Override content and direct phoneme chunks are constrained to the model's vocabulary. The worker loads verified local models and launches no subprocesses. uccharan's published C library uses embedded English data with its optional download feature disabled in the default build. The worker also sets its process-local offline option and emits diagnostics on stderr. The standalone validation inspected native modules and found zero worker-owned TCP or UDP endpoints at readiness and after synthesis. Endpoint snapshots can miss short-lived connections.

The build preserves the component licenses, model and voice credits, uccharan data provenance, Microsoft runtime terms, and ONNX Runtime notices with the source route. Remaining release gates are the English dictionary provenance and eSpeak-derived data terms, Microsoft CRT distributor rights, and the corresponding-source check for the exact ONNX Runtime binary. The local research archive uses the same ONNX Runtime version as the Python baseline. Qualify an appropriately serviced version for public release. [Third-party notices](../../THIRD_PARTY_NOTICES.md#poc-05-native-dotnet-runtime).

## 5. Validation results

### Phonemization and audio quality

The same expression settings, model assets, and WAV format were used in both processes. When the .NET worker received Python's filtered phoneme chunks, the model token IDs and voice style rows matched. All 62 WAVs were byte-identical to the Python reference. The measured sample counts, durations, peak and RMS levels, and quiet-window distributions were equal. The largest PCM difference was 0 least-significant bits. Cosine similarity was 1 to floating-point rounding. These measurements cover the delivered PCM16 waveform.

| Matched-input result across 62 pairs | Minimum | Median | Maximum |
|---|---:|---:|---:|
| Samples | 43,200 | 172,200 | 326,280 |
| Duration (s) | 1.800 | 7.175 | 13.595 |
| Peak amplitude relative to full scale | 0.438 | 0.591 | 1.000 |
| RMS amplitude relative to full scale | 0.057 | 0.078 | 0.092 |
| 10 ms quiet windows at or below −50 dBFS RMS | 75 | 196 | 540 |

Natural-text synthesis produced identical phoneme chunks and WAVs in 50 of 62 pairs. All 28 expression-profile pairs matched, as did the explicit segmented pacing case and the tested ellipsis, question, punctuation, and annotated name. Both accents matched on the probe for ordinal numbers, currency, decimals, percent, BBC/NASA/U.S., the `read` and `record` homographs, and contractions. The accent probe distinguished the US and British readings of `schedule`, `herb`, `past`, and `dance` as expected from the reference.

| Difference | Observed phones and timing |
|---|---|
| Plain `Siobhan` and mixed names | Misaki omitted `Siobhan`, `Nguyen`, and `Saoirse` in the relevant cases. uccharan attempted all three. Its `Siobhan` phones differed from the explicit `ʃəvˈɔn` reference and `Saoirse` received a consonant-heavy reading. The multi-name take was 1.175–1.200 s longer. The explicit name override matched in all four voices. |
| Formatted dates and times | Both said the three numeric date groups in sequence. The American reading of `zero` changed phonemes, and both accents shifted stress in `seventeen`. Durations changed by −0.150 s (American) and +0.050 s (British). |
| Abbreviations | `Dr.` remained `doctor`. The two frontends agreed on the acronyms, while uccharan read `St. James Street` as `Street James Street`. Python omitted `St.`. The take changed by +0.375–0.425 s. This requires a context-sensitive `Saint` test before adopting the candidate. |
| Unfamiliar tokens | uccharan spelled `Qzxwv` and produced a reading for `Zyvraq`. Python skipped both. This was the largest duration difference at +2.125 s for each primary voice. |

The 186 WAVs are available at `output/audio/poc-05/blind.html` and `output/audio/poc-05/index.html`. The identified page includes the matched-inference track, and `comparisons.json` includes the phonemes and objective timing and signal measurements. The observations above come from phone and PCM inspection. Maintainer listening remains necessary for acceptance of pronunciation, prosody, and expression.

### Performance and package sizes

The [benchmark report](../benchmarks/2026-12-06-kokoro-dotnet-runtime.md) describes the input passages, machine, matching launch configuration, host workload, distribution measurements, and sustained testing.

Balanced median readiness was 1.18 s for .NET and 3.12 s for Python. Median warm short, medium, and long latencies were 0.72 / 3.95 / 12.83 s for .NET and 0.77 / 4.14 / 13.45 s for Python. Median ready working set was 386.2 MiB for .NET and 632.9 MiB for Python.

In the matched 45-second synthetic host windows, .NET skipped 353 of 2,700 slots and Python skipped 359. Both workers delivered 14 complete WAVs during the window. This single trial per worker showed similar host interference.

The local .NET ZIP is 346.09 MiB compressed and 426.52 MiB extracted. The Python FP32 reference is 382.13 MiB compressed and 602.94 MiB extracted. Two independent .NET builds produced SHA-256 `2a21054ba1405b1860a95d2be6b422955e34a031f938fa10f2143e9a224b2080`.

### Commands and outcomes

The commands use `.\.venv\Scripts\python.exe` as `python`. The two workers were exercised on the same development machine. `$pythonBundle` is `output/distribution/commentary-lab-win-x64-poc04-final`. `$native` is `output/distribution/poc-05-review/commentary-lab-win-x64-dotnet`. The soak and listening build used the default output path and had the same 247 non-documentation file hashes as `$native`.

| Command or procedure | Result |
|---|---|
| `python scripts/download_kokoro.py --verify-only` and `python -m scripts.build_dotnet_runtime fetch` | All 30 reference model assets and the pinned dependency inputs verified. The direct sandbox network probe could not connect. Package retrieval and the explicit NuGet fetch used authorized network access. |
| From `src/runtime-dotnet`, `dotnet list CommentaryWorker.csproj package --vulnerable --include-transitive --source https://api.nuget.org/v3/index.json` | NuGet reported no advisories for the managed dependency graph from that feed. This check covers the NuGet graph. |
| `python -m scripts.build_dotnet_runtime build --output $native`, the same command with `--output output/distribution/reproduction/poc-05-review/commentary-lab-win-x64-dotnet`, and `python -m scripts.build_dotnet_runtime verify --output $native` | Identical ZIP hashes, 250 verified installed files plus the file inventory, and zero Python artifacts. Early builder checks failed on a Python 3.11-only hash API and a NuGet hash representation mismatch. The final script hashes the official signed package bytes against their pins. |
| `python -m scripts.validate_runtime --archive "$native.zip" --output output/benchmarks/poc-05/isolation.json --worker-arg=--cpu-profile --worker-arg=balanced` | A non-admin user ran the worker from a read-only spaced Unicode path with a separate empty working directory and System32-only PATH. Verified nine app-local modules, voice discovery, structured errors, UTF-8/CRLF and bounded framing, exact phoneme replay, FIFO shutdown, and startup rejection of missing or corrupt models. Both endpoint snapshots were empty. The probe resolves Windows short-path module names before comparing install roots. |
| `python -m scripts.validate_runtime --archive "$pythonBundle.zip" --output output/benchmarks/poc-05/isolation-python-regression.json` | The Python reference passed the existing app-local Python and CRT checks, read-only UTF-8 synthesis, FIFO shutdown, asset rejection, and the Python network audit hook. |
| `python -m scripts.dotnet_review samples --python-bundle $pythonBundle`, `python -m scripts.dotnet_review verify`, and `System.Media.SoundPlayer.Load()` over the review WAVs | Verified both listening pages and 186 WAVs. Windows accepted all 186 WAVs. |
| `python -m scripts.runtime_stability --bundle output/distribution/commentary-lab-win-x64-dotnet --output output/benchmarks/poc-05/stability-balanced.json --worker-arg=--cpu-profile --worker-arg=balanced` | Completed 500 timed requests and 15 additional FIFO requests in 1,800.10 s. All five queue and cancellation probes passed. No unexpected failures. Graceful exit in 0.092 s. |
| `python -m scripts.benchmark_dotnet_runtime --python-bundle $pythonBundle --dotnet-bundle $native --launches 3 --warmups 1 --repeats 2 --host-seconds 45 --host-cpus 4 --entities 12000` | Both workers completed three Default and three Balanced launches. .NET also completed Low Impact and Performance pilots. The idle-host and both loaded-host trials completed. |
| `python -m unittest discover -s tests -v`, `python -m pip check`, and `python -m compileall -q src scripts tests` | All 20 offline Python tests passed. Dependency and syntax checks passed. |
| From `src/runtime-dotnet`, `dotnet run --project ../../tests/runtime-dotnet/RuntimeTests.csproj -p:NuGetAudit=false` and then `dotnet run --project ../../tests/runtime-dotnet/RuntimeTests.csproj --no-restore` | Six tests passed with no models or native assets. The first compile exposed a collection expression incompatible with `ReadOnlyMemory<byte>`. The corrected run checks framing, request bounds, expression controls, Kokoro chunking, PCM conversion, and EOF draining. |
| `dotnet build examples/runtime-csharp/RuntimeExample.csproj --nologo -p:NuGetAudit=false` and `dotnet run --no-build --project examples/runtime-csharp/RuntimeExample.csproj -- $bundle $wav` for both workers | The example built with zero warnings and errors. Both workers reported 28 voices and returned 134,444 WAV bytes asynchronously. |
| `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File scripts/Test-DotNetRuntime.ps1 -Bundle output/distribution/commentary-lab-win-x64-dotnet` | Windows PowerShell ran the worker with a System32-only PATH and returned a valid WAV for each of the four review voices. The default AllSigned policy rejected the initial direct script invocation. The verification used a process-local setting. |
| `Get-VM` and `Test-Path "$env:SystemRoot/System32/WindowsSandbox.exe"` | Hyper-V inventory access was denied and Windows Sandbox was unavailable. The ZIP was exercised under local ACL and environment isolation. |
| `git diff --check` and local link validation for changed Markdown | Whitespace and Markdown target checks passed. |

## 6. Known limitations

- The candidate uses a distinct linguistic pipeline. Names, ambiguity resolution, normalization, contraction stress, boundaries, and expressive punctuation require review. The exact-phoneme extension is specific to the .NET worker.
- Native inference uses one CPU session and returns complete WAVs. Active cancellation is cooperative at inference boundaries.
- Clean standard-user Windows validation with networking disconnected and without Python, the .NET Runtime, or developer tools is outstanding. The local process ran under a non-admin token with the app-local modules confirmed.
- The package uses the prebuilt C ABI and retains its embedded languages and resources. A smaller source build could exclude unused data if it keeps the selected English modes and notices.

## 7. Outstanding questions

- Which differences in the blind corpus are audible, and which are acceptable for each priority voice?
- Can the four Misaki dictionaries and derived data be cleared for commercial redistribution? Can the exact native component obligations and CRT rights be confirmed for downstream distribution?
- How do the chosen CPU settings behave along the frame and audio budgets of the eventual host?

## 8. Recommended next phase

Finish qualification of the native candidate before making it the default. Review the matched audio with the maintainer, fix or document the highest-impact normalization and punctuation differences, resolve redistribution gates, and rerun the ZIP check in an offline clean Windows x64 VM. A later phase can evaluate deterministic orchestration using whichever runtime passes those gates.
