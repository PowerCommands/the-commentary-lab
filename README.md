# The Commentary Lab

A proof-of-concept project that tests how speech synthesis and AI can be combined to create a commentator, presenter, narrator, or similar spoken persona.

> **Status: POC 07 – Conditional go for local integration.** The self-contained Windows x64 worker supports 28 English voices, application pronunciation dictionaries and protocol v1. The serviced build passed the short mixed probe and developer-machine checks. Its planned one-hour measurement stopped after about 51 minutes, and its all-profile host benchmark did not start. The four-hour endurance test is no longer an acceptance requirement. The versioned ZIP remains an internal candidate with public release gates recorded in the [POC 07 report](docs/phases/POC-007-final-runtime-hardening-and-distribution-qualification.md).

## Objectives

- Evaluate local, offline-capable speech synthesis engines for quality, latency, and resource use.
- Explore ways to produce text for spoken commentary: fixed templates, structured data, events, and language models.
- Develop an architecture in which speech synthesis engines and language models are interchangeable.
- Produce reproducible, measurable results and publish them openly.
- Stay application-independent, so the results can serve games, presentations, live streams, dashboards, or any other source of events, without being tied to one of them.

## Research areas

- Local neural text-to-speech, starting with Kokoro-82M on ONNX Runtime.
- Voice selection, pronunciation, speech rate, and expressiveness for commentary and presentation.
- Latency and real-time behavior on CPU, with optional GPU acceleration.
- Template-based and language-model-based generation of dynamic text.
- Commentary driven by structured data and by events.
- Multi-speaker dialogue and voice personalities.
- Audio caching, scheduling, and playback.
- Deployment and integration with external applications, including native and C# hosts.

## Principles

- **Open source and public.**
- **Application-independent:** not coupled to any specific game, product, or external application.
- **Local and offline first** where practical.
- **GPU optional:** every feature must work on CPU.
- **External AI services** only through optional providers.
- **Interchangeable** speech synthesis engines and language models.
- **Reproducible and measurable:** decisions are based on evidence.
- **Minimal dependencies** and no premature complexity.
- **English** for all code, documentation, and messages.

The full development guidelines are in [AGENTS.md](AGENTS.md).

## Current status

| Area | Status |
|---|---|
| Repository structure, development guidelines, licensing | Implemented (POC 00) |
| Local speech synthesis with Kokoro-82M and ONNX Runtime | Implemented (POC 01) |
| Voice quality and speech characteristics evaluation | POC 02 generated matched takes and recorded human voice observations. |
| Runtime integration and distribution | POC 03 provides a local Windows x64 prototype and a C# integration example. |
| Model optimization and runtime performance | POC 04 compares model precision, CPU scheduling, runtime footprint, and host coexistence. |
| Python-free native runtime | POC 05 adds a .NET 10 Windows x64 worker and compares it with the Python FP32 reference. |
| Native runtime qualification | POC 06 tests the native worker with pronunciation dictionaries, extended distribution checks, and an external host contract. |
| Final runtime hardening | POC 07 adds response-pipe recovery, CPU arena reclamation for large chunks, a serviced ONNX Runtime package and build SDK, and a versioned Windows ZIP with a software bill of materials. |
| Language models, dynamic text, commentary orchestration | Future research |

## Architecture vision

The long-term goal is a modular pipeline that turns events or data into spoken audio:

```mermaid
flowchart LR
    SRC["Data or event source"] --> ADP["Integration adapter"]
    ADP --> ORC["Commentary orchestration"]
    ORC --> TPL["Text template engine"]
    ORC --> LLM["Language model provider"]
    ORC --> TTS["Speech synthesis provider"]
    PRS["Voice and personality configuration"] --> ORC
    TTS <--> CCH["Cache"]
    TTS --> AUD["Audio processing"]
    AUD --> OUT["Playback and export"]
```

Speech synthesis engines and language models sit behind narrow provider interfaces, so they can be replaced. External applications connect through adapters, never directly to the core. This is a concept, not an implemented design. See [docs/architecture/overview.md](docs/architecture/overview.md) for the components and open questions.

## Repository structure

```text
the-commentary-lab/
├── AGENTS.md                 Instructions for AI coding agents (single source of truth)
├── CLAUDE.md                 Imports AGENTS.md for Claude Code
├── README.md                 This file
├── LICENSE                   Apache License, Version 2.0
├── NOTICE                    Copyright and attribution notice
├── CHANGELOG.md              Notable changes
├── CONTRIBUTING.md           How to contribute
├── SECURITY.md               How to report vulnerabilities
├── THIRD_PARTY_NOTICES.md    Third-party components and their licenses
├── .editorconfig             Editor formatting rules
├── .gitattributes            Line endings and binary file handling
├── .gitignore                Excluded files (environments, models, audio, secrets, output)
├── docs/
│   ├── architecture/         Architecture vision and design decisions
│   ├── research/             Research notes on engines, models, and techniques
│   ├── benchmarks/           Curated, published benchmark reports
│   └── phases/               Phase reports (one per POC phase)
├── src/                      Python package and C# worker
├── tests/                    Offline automated tests
├── scripts/                  Utility and benchmark scripts
├── examples/                 Curated examples intended for publication
├── models/                   Local model files, not committed
└── output/                   Generated audio and local results, not committed
```

## Roadmap

The roadmap is provisional and may change based on experimental results.

### POC 00 – Project Initialization

Repository structure, documentation, licensing, and development guidelines. Report: [docs/phases/POC-000-project-initialization.md](docs/phases/POC-000-project-initialization.md).

### POC 01 – Local Speech Synthesis with Kokoro-82M

Evaluate local English speech synthesis using Kokoro-82M and ONNX Runtime through a command-line application. See the [phase report](docs/phases/POC-001-local-speech-synthesis-with-kokoro-82m.md).

### POC 02 – Voice Expression and Emotional Variation

Compare punctuation, speech rate, pronunciation, and segmented pacing through matched commentary and presentation samples. See the [phase report](docs/phases/POC-002-voice-expression-and-emotional-variation.md).

### POC 03 – Standalone Runtime and Distribution

Run a persistent local worker from a Windows x64 ZIP containing its private interpreter, dependencies and speech assets. See the [phase report](docs/phases/POC-003-standalone-runtime-and-distribution.md).

### Future research

- Alternative speech synthesis engines.
- Local language models.
- Dynamic text generation.
- Structured data-driven commentary.
- Event-driven commentary.
- Multi-speaker dialogue.
- Voice personalities.
- Audio caching and scheduling.
- External application APIs.

## Getting started

Run the following PowerShell commands from the repository root with 64-bit Python 3.10. The ONNX Runtime Windows wheel requires the [Microsoft Visual C++ x64 runtime](https://onnxruntime.ai/docs/install/#requirements).

```powershell
py -3.10 -m venv .venv
$tagger = 'https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl#sha256=1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85'
.\.venv\Scripts\python.exe -m pip install -c constraints-windows.txt -e '.[cpu]' $tagger
.\.venv\Scripts\python.exe scripts/download_kokoro.py
```

The setup downloads the English tagger and about 340 MB of Kokoro assets. The asset downloader verifies SHA-256 checksums. Synthesis uses local files after setup.

```powershell
.\.venv\Scripts\commentary-tts.exe --list-voices
.\.venv\Scripts\commentary-tts.exe --text 'Welcome to The Commentary Lab.' --voice af_heart --speed 1.0 --output output/audio/welcome.wav
.\.venv\Scripts\python.exe scripts/evaluate_kokoro.py samples
.\.venv\Scripts\python.exe scripts/evaluate_kokoro.py benchmark
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The defaults are CPU, `af_heart`, `1.0` speed, `models/kokoro-v1.0`, and `output/audio/speech.wav`. The CLI accepts speeds from `0.5` to `2.0` and writes mono PCM16 WAV at Kokoro's native 24 kHz. Listening samples go to `output/audio/poc-01/` and benchmark JSON goes to `output/benchmarks/`.

For a compatible NVIDIA GPU, the optional `.[cuda]` extra installs the CUDA build of ONNX Runtime. Use a separate virtual environment with that extra in place of `.[cpu]` and pass `--device gpu`. On the tested RTX 5090, CUDA failed with a missing kernel image and DirectML failed on a convolution. Use the CPU setup on that machine. [Benchmark report](docs/benchmarks/2026-12-06-kokoro-82m.md).

## POC 02 listening review

With the CPU environment and the same local assets, generate and verify the review package:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_expression samples
.\.venv\Scripts\python.exe -m scripts.evaluate_expression verify
Invoke-Item output/audio/poc-02/index.html
```

The page opens from disk and plays the 28 primary takes and 76 matched diagnostics. `guide.json` records each passage, synthesis settings, audio paths, and measurements. Human listening identified `am_michael` and `bm_george` as primary candidates for expressive delivery. `bf_emma` remains a candidate for further evaluation, and `af_heart` remains available for neutral delivery and comparisons. See the [qualitative observations](docs/phases/POC-002-voice-expression-and-emotional-variation.md#human-listening-observations).

## POC 03 standalone worker

The Windows x64 ZIP contains a private CPython interpreter, CPU ONNX Runtime, the English frontend, and all 28 verified Kokoro voice packs. A consuming application launches one worker and exchanges JSON Lines over redirected pipes. Each successful synthesis response carries a complete 24 kHz mono PCM16 WAV. See the [protocol](docs/architecture/runtime-protocol.md) for request examples and the queue and cancellation rules.

From the repository root, use the [CPU development environment and local models](#getting-started). Build input fetches are explicit. The build and all runtime operations use local files.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/download_kokoro.py --verify-only
.\.venv\Scripts\python.exe -m scripts.build_runtime fetch
.\.venv\Scripts\python.exe -m scripts.build_runtime build
.\.venv\Scripts\python.exe -m scripts.build_runtime verify
```

The build produces `output/distribution/commentary-lab-win-x64-poc03.zip` and the corresponding extracted directory. Use a fresh `--output` path to build a second copy. Extract the ZIP anywhere on the target machine. The worker needs no system Python, .NET, package manager or API credentials. The C# example requires a .NET 8 SDK on the developer machine.

```powershell
$runtime = (Resolve-Path output/distribution/commentary-lab-win-x64-poc03).Path
@'
{"id":"voices","op":"voices"}
{"id":"stop","op":"shutdown"}
'@ | & "$runtime/python/python.exe" -B "$runtime/worker.py"
dotnet run --project examples/runtime-csharp/RuntimeExample.csproj -- $runtime output/audio/poc-03-csharp.wav
.\.venv\Scripts\python.exe -m scripts.validate_runtime
.\.venv\Scripts\python.exe -m scripts.benchmark_runtime --output output/benchmarks/poc-03-runtime.json
.\.venv\Scripts\python.exe -m scripts.runtime_regression samples
.\.venv\Scripts\python.exe -m scripts.runtime_regression verify
Invoke-Item output/audio/poc-03/index.html
```

Generate and verify the POC 02 listening package first to supply the comparison reference. See the [phase report](docs/phases/POC-003-standalone-runtime-and-distribution.md) for validation scope and the [third-party notices](THIRD_PARTY_NOTICES.md#poc-03-local-distribution) for redistribution questions still open before public release.

## POC 04 runtime optimization

Use the [POC 03 build inputs](#poc-03-standalone-worker) and the existing CPU environment. The first command is an explicit download of the seven experimental graphs. The subsequent commands are local.

```powershell
.\.venv\Scripts\python.exe scripts/download_kokoro.py --variants
.\.venv\Scripts\python.exe scripts/download_kokoro.py --variants --verify-only
$bundle = 'output/distribution/commentary-lab-win-x64-poc04'
.\.venv\Scripts\python.exe -m scripts.build_runtime build --trim-tests --output $bundle
.\.venv\Scripts\python.exe -m scripts.build_runtime verify --output $bundle
.\.venv\Scripts\python.exe -m scripts.benchmark_optimization models --bundle $bundle --launches 2 --repeats 3
.\.venv\Scripts\python.exe -m scripts.benchmark_optimization cpu --bundle $bundle --launches 2 --repeats 4
.\.venv\Scripts\python.exe -m scripts.benchmark_optimization host --bundle $bundle --launches 3 --repeats 1 --warmups 0 --host-seconds 15 --cpu reference --cpu one --cpu two --cpu four --cpu eight-spin
.\.venv\Scripts\python.exe -m scripts.runtime_stability --bundle $bundle --output output/benchmarks/poc-04/stability.json --worker-arg=--cpu-profile --worker-arg=balanced
.\.venv\Scripts\python.exe -m scripts.optimization_review samples --bundle $bundle
.\.venv\Scripts\python.exe -m scripts.optimization_review verify
Invoke-Item output/audio/poc-04/index.html
```

The archive uses the pinned FP32 reference by default. To assemble a separate local candidate archive, pass its pinned filename to `--model` and choose a fresh `--output` location. Retain the FP32 archive for fallback. The optional `--trim-tests` switch omits selected upstream test suites from the runtime package. Build outputs, audio, and raw measurements stay under the ignored `output/` tree.

Launch a Q8/FP16 experimental archive with `--graph disabled --no-spin`. That export failed during startup with full graph optimization. The listening generator uses the tested flags for Q8/FP16.

The private worker accepts `--cpu-profile low-impact`, `--cpu-profile balanced`, or `--cpu-profile performance` at process launch. Each profile is independent of the delivery profile in a synthesis request. See the [launch settings](docs/architecture/runtime-protocol.md#cpu-and-model-selection), [measurements](docs/benchmarks/2026-12-06-kokoro-runtime-optimization.md), and [redistribution obligations](THIRD_PARTY_NOTICES.md#poc-04-experimental-model-exports).

## POC 05 Python-free Windows worker

These historical commands use the POC 05 source revision, .NET SDK 10.0.201 and the [CPU development environment and local models](#getting-started). The fetch step accesses the pinned sources. Build and verification use local inputs. Use the [current build guide](docs/architecture/windows-distribution.md#reproduce-the-build) for POC 07.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python scripts/download_kokoro.py --verify-only
& $python -m scripts.build_dotnet_runtime fetch
& $python -m scripts.build_dotnet_runtime build
& $python -m scripts.build_dotnet_runtime verify
$native = 'output/distribution/commentary-lab-win-x64-dotnet'
dotnet run --project examples/runtime-csharp/RuntimeExample.csproj -- $native output/audio/poc-05-csharp.wav
& $python -m scripts.validate_runtime --archive "$native.zip" --output output/benchmarks/poc-05/isolation.json
```

The ZIP, its SHA-256 sidecar, and the extracted directory are under `output/distribution/`. A Windows x64 host launches `CommentaryWorker.exe` directly and communicates over JSON Lines. The distribution includes CoreCLR, ONNX Runtime CPU, the English frontend, and all 28 pinned voices. The extracted worker requires no Python installation, separate .NET runtime, or elevated permissions. FP32 remains the model for this phase. The example host runs on .NET 8. [Worker protocol](docs/architecture/runtime-protocol.md).

On a Windows system with only the extracted ZIP and [the PowerShell smoke test](scripts/Test-DotNetRuntime.ps1), run `./Test-DotNetRuntime.ps1 -Bundle <extracted-directory>` to verify startup, the voice catalogue, WAV synthesis on all four review voices, and shutdown.

Generate the listening comparison against the same-procedure POC 04 FP32 build, using its chosen directory as `$reference`. Open the blind page first for an unlabelled A/B review.

```powershell
$reference = 'output/distribution/commentary-lab-win-x64-poc04-final'
& $python -m scripts.dotnet_review samples --python-bundle $reference
& $python -m scripts.dotnet_review verify
Invoke-Item output/audio/poc-05/blind.html
& $python -m scripts.benchmark_dotnet_runtime --python-bundle $reference
& $python -m scripts.runtime_stability --bundle $native --output output/benchmarks/poc-05/stability-balanced.json --worker-arg=--cpu-profile --worker-arg=balanced
```

See the [phase report](docs/phases/POC-005-python-free-native-dotnet-runtime.md) and [third-party notices](THIRD_PARTY_NOTICES.md#poc-05-native-net-runtime) for the adoption and redistribution gates.

## POC 06 native runtime qualification

The [POC 06 report](docs/phases/POC-006-native-runtime-qualification-and-release-readiness.md) records the baseline distribution and qualification commands. A host launches `CommentaryWorker.exe`, waits for `ready`, and streams protocol v1 JSON Lines over redirected pipes. Use an explicit `--cpu-profile balanced` for general-purpose integration. To give an installation its own English pronunciations, pass a local UTF-8 JSON file with `--pronunciation-dictionary`. See the [dictionary format](docs/architecture/runtime-protocol.md#application-pronunciation-dictionary) and [C# example](examples/runtime-csharp/README.md).

```powershell
$python = '.\.venv\Scripts\python.exe'
$candidate = 'output/distribution/poc-06/commentary-lab-win-x64-dotnet'
$baseline = 'output/distribution/poc-05-review/commentary-lab-win-x64-dotnet'
$dictionary = 'examples/runtime-csharp/pronunciations.json'
& $python -m scripts.validate_runtime --archive "$candidate.zip" --output output/benchmarks/poc-06/isolation.json --pronunciation-dictionary $dictionary --worker-arg=--cpu-profile --worker-arg=balanced
& $python -m scripts.dotnet_review samples --dotnet-bundle $candidate --baseline-dotnet-bundle $baseline --pronunciation-dictionary $dictionary --output output/audio/poc-06
& $python -m scripts.dotnet_review verify --output output/audio/poc-06
& $python -m scripts.dotnet_review controls --dotnet-bundle $candidate --output output/audio/poc-06
Invoke-Item output/audio/poc-06/blind.html
```

The identified page includes the Python reference, the POC 05 native worker, and the POC 06 candidate with exact-input and example dictionary tracks. The [release review](THIRD_PARTY_NOTICES.md#poc-06-redistribution-assessment) describes the commercial redistribution gates.

## POC 07 final runtime hardening

The internal Windows x64 candidate is `output/distribution/poc-07/commentary-lab-0.1.0-poc.7.1-win-x64-internal.zip`. Build from the pinned SDK and local inputs, and verify the checksum and inventory before extracting. The archive includes the self-contained runtime, language resources, FP32 model, 28 voices and a CycloneDX SBOM. The worker runs offline under an ordinary Windows user account. [Build and clean-machine procedure](docs/architecture/windows-distribution.md)

Use the [application and Unity integration guide](docs/architecture/windows-host-integration.md) and [C# example](examples/runtime-csharp/README.md) to start the worker as a separate process. The serviced candidate listening page is `output/audio/poc-07-onnx-1.32/index.html`. Use `blind.html` for differing same-input native comparisons. [Qualification measurements](docs/benchmarks/2026-12-06-kokoro-final-runtime-qualification.md) · [Dependency and redistribution gates](docs/architecture/runtime-dependency-assessment.md)

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening an issue or pull request. Report security issues as described in [SECURITY.md](SECURITY.md), not through public issues.

## License

Copyright 2027 PowerCommands

This project is licensed under the **Apache License, Version 2.0**. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

Third-party software, model weights, voice assets, datasets, and generated audio are subject to their own licenses and terms. These apply independently of the project license and can differ from it. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
