# POC 03 – Standalone Runtime and Distribution

## 1. Executive summary

POC 03 produced a Windows x64 ZIP containing a private Python interpreter, the existing English synthesis pipeline, the FP32 Kokoro graph and 28 voice packs. A persistent worker exposes a versioned JSON Lines protocol and returns complete native-rate WAVs in memory. An independent C# console program demonstrated asynchronous consumption. The local ZIP is 386.21 MiB compressed and 620.21 MiB extracted. Same-host isolation passed. A disconnected clean Windows VM and public redistribution clearance remain open.

## 2. Initial state

POC 01 established the CPU Kokoro-82M workflow. POC 02 added configurable rates, punctuation and pronunciation preparation, explicit segments, pauses and optional join fades. Both phases ran from a development Python environment. The existing provider cached a model session, lazily built accent frontends and returned native 24 kHz samples. The maintainer's POC 02 listening observations now identify `am_michael` and `bm_george` as primary expressive voices and `bf_emma` for further work. `af_heart` remains in the catalogue and in the benchmark for comparison. [POC 01](POC-001-local-speech-synthesis-with-kokoro-82m.md), [POC 02](POC-002-voice-expression-and-emotional-variation.md).

## 3. Work performed

- Added the [worker](../../src/commentary_lab/worker.py), [runtime rendering entry point](../../src/commentary_lab/runtime.py), [protocol specification](../architecture/runtime-protocol.md), and [standalone launcher](../../scripts/runtime_entry.py). Updated the existing WAV writer to share one PCM encoder between file and memory output.
- Added the [build and integrity script](../../scripts/build_runtime.py), [pinned build inputs](../../scripts/runtime-inputs.txt), [C# example](../../examples/runtime-csharp/Program.cs) and its project file, and [offline protocol tests](../../tests/test_runtime.py).
- Added the [validation client](../../scripts/runtime_client.py), [Windows isolation test](../../scripts/validate_runtime.py), [benchmark script](../../scripts/benchmark_runtime.py), [benchmark report](../benchmarks/2026-12-06-standalone-runtime-cpu.md), and [listening comparison generator](../../scripts/runtime_regression.py).
- Updated the [README](../../README.md), [architecture](../architecture/overview.md), [changelog](../../CHANGELOG.md), [third-party notices](../../THIRD_PARTY_NOTICES.md), [phase index](README.md), [benchmark index](../benchmarks/README.md), [output instructions](../../output/README.md), and [POC 02 report](POC-002-voice-expression-and-emotional-variation.md). No tracked files were deleted.

### Distribution

```text
worker.py, PROTOCOL.md
python/                  Private CPython, standard library and app-local CRT
app/commentary_lab/      Worker, expression, Kokoro provider and WAV encoder
packages/                Pinned dependencies, lexicons and English tagger
models/                  FP32 graph, tokenizer and 28 English voice packs
licenses/                Upstream attributions, extra licenses and source archives
LICENSE, NOTICE, THIRD_PARTY_NOTICES.md
kokoro-sha256.txt, file-sha256.txt, runtime-packages.json
```

The worker resolves paths from the launcher and runs on CPU. The output transport uses memory. The end user extracts the ZIP and can launch the bundled interpreter through an absolute path. Windows supplies its system Universal CRT. The builder takes the English tagger and CPython from pinned upstream archives, copies the version-checked CPU environment's runtime dependency closure and verifies available installed wheel hashes. The output includes no CUDA runtime or .NET runtime. The C# example is built separately.

## 4. Decisions

### Runtime alternatives

Only the selected implementation was built and timed. The comparisons below describe dependencies, deployment and expected behavior from the documented designs.

| Option | Dependencies, size and licensing | Performance and speech compatibility | Implementation, integration and portability |
|---|---|---|---|
| Private embeddable CPython | Uses a publisher-provided isolated Windows x64 interpreter, app-local MSVC DLLs and inspectable Python packages. Observed 620.21 MiB installed and 386.21 MiB ZIP. Existing notices and replacement paths remain available. | Reuses the same FP32 session and English preparation. Startup, memory and latency were measured. Matched WAVs were byte-identical in the test corpus. | Selected. Small packaging surface with plain files. The process protocol is host-language independent. Linux and macOS would need their own interpreter and wheel assembly. |
| PyInstaller | One-folder mode can ship private Python and native dependencies. One-file mode extracts bundled files on launch. GPL-2.0 packaging has an exception for distributing produced applications. | The synthesis path can be equivalent with correct data and import collection. One-file mode adds extraction work. Size, working set and timing were unmeasured. | Rejected for this prototype. Collecting spaCy metadata, tagger and Misaki resources, and preserving replaceable LGPL files adds packaging work. Supports multiple OS builds. [Modes](https://www.pyinstaller.org/en/stable/operating-mode.html), [license](https://pyinstaller.org/en/stable/license.html). |
| Nuitka | Standalone mode compiles Python modules and packages supporting files and CPython. It adds a C compiler and a freeze configuration. The upstream compiler uses AGPL-3.0 with a runtime exception. | The same compiled or native libraries could preserve speech behavior. No size, startup, memory or synthesis gain was measured. ONNX inference would still run in native code. | Rejected for this prototype. Extra compiler and data-collection work offers uncertain benefit for the dominant inference cost. Builds are platform specific. [Nuitka manual and terms](https://github.com/Nuitka/Nuitka#license). |
| Native C/C++ ONNX Runtime | Can ship the MIT ONNX engine, model, voice packs, platform CRT and a frontend. Eliminating Python and its package tree could reduce size. The frontend and lexicon licenses would still apply. | Already uses the same native CPU engine underneath Python. Equivalent inputs can preserve the inference path. A rewritten G2P could change phones, timing and delivery. Size, memory and performance for a complete native pipeline remain unmeasured. | Deferred. The frontend, model preparation, expression assembly and audio ABI require a tested implementation. Native libraries can target multiple OSes, with platform-specific builds and memory ownership rules. [ONNX Runtime](https://onnxruntime.ai/docs/get-started/with-c.html), [pinned Kokoro export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231). |
| Self-contained .NET with ONNX Runtime | The .NET runtime and the native ONNX library can ship together as a target-specific build. The footprint depends on publishing mode and the frontend. The ONNX library is MIT and .NET has its own runtime and third-party notices. | The ONNX binding accepts the same tensor values. Startup, memory and speech quality depend on the G2P port and publishing configuration. No comparable measurements were collected. | Deferred. Managed integration is convenient for C# but the frontend port and cross-language integration would be additional work. A separate .NET worker could still use the same local protocol. [C# ONNX Runtime](https://onnxruntime.ai/docs/get-started/with-csharp.html), [.NET publishing](https://learn.microsoft.com/en-us/dotnet/core/deploying/). |
| sherpa-onnx Kokoro | Provides existing native speech bindings and ready-made Kokoro assets. Its documented Kokoro path includes eSpeak NG language resources, which carry GPL terms. | Uses a different phonemization frontend and model packaging. Misaki annotations, voice style preparation, expression parity and resource usage would need independent validation. | Deferred. It reduces implementation effort for a native solution. The frontend compatibility change and eSpeak licensing require a separate project decision. [sherpa-onnx Kokoro](https://k2-fsa.github.io/sherpa/onnx/tts/pretrained_models/kokoro.html), [eSpeak NG license](https://github.com/espeak-ng/espeak-ng#license-information). |

The FP32 graph accepts padded integer phoneme IDs, a 256-float voice style row indexed by input phone count, and a floating-point speed. The provider handles the tokenizer mapping and splits at up to 400 phonemes, preferring sentence boundaries. Misaki and spaCy handle English word and number preparation, part-of-speech tagging, US and UK lexicon lookup, and inline IPA annotations before inference. A native or managed rewrite must preserve those behaviors, segment pacing and WAV conversion to reuse the existing tests. The ONNX graph handles waveform inference only. [Provider](../../src/commentary_lab/kokoro.py), [Misaki English examples](https://github.com/hexgrad/misaki#english-usage).

The unchanged FP32 graph, tokenizer and 28 voice packs alone account for 324.40 MiB extracted in every packaging option that retains them. The 294.54 MiB interpreter and package tree indicates the scale of the footprint a native frontend could address. A complete replacement would still include ONNX Runtime, language resources and its own dependencies.

### Transport, queue and audio

Standard pipes give the parent one local worker connection and work in C#, C++, and Python. Windows named pipes could support independent reconnecting clients or binary framing, at the cost of discovery, access controls and more platform-specific code. An in-process native or managed API could share audio buffers and avoid marshaling, but would need a separate ABI and lifecycle integration for each host language. A local HTTP server would add sockets, startup coordination and a network-addressable surface. The prototype uses JSON Lines over stdin and stdout, with diagnostics on stderr.

The worker initializes once, reports readiness and then retains the same CPU session. Its reader accepts and validates messages while the synthesis thread drains a FIFO with up to four waiting jobs. Control replies and synthesis completion are correlated by ID. Queued cancellation removes a job immediately, and active cancellation is cooperative between inference chunks. Shutdown and EOF drain accepted jobs before exit. [Protocol and examples](../architecture/runtime-protocol.md).

Base64 WAV keeps the request and its complete audio result in one framed message and avoids temporary files. Its bytes cost roughly one third more than raw WAV in transport. Temporary files would simplify integration with file-only playback APIs and require writable locations and cleanup. A separate binary pipe would reduce serialization and copying but require framing and coordination. Shared memory would also require explicit ownership and lifetime rules. The current payload is 24 kHz mono PCM16.

The provider yields successive waveforms. The expression layer assembles the full request and can fade edges at explicit joins. A future progressive adapter could buffer a segment or boundary tail and release previous data as chunks finish. It would need to define which audio remains usable after cancellation or error and how pipe backpressure affects scheduling. The benchmark reports internal first waveform availability and host-side availability of a complete playable WAV separately.

### Licensing and redistribution

The reviewed sources declare Apache-2.0 for the pinned Kokoro graph and the voice collection. The archive retains model cards and attribution, the tagger's MIT license and resource notices, ONNX Runtime and NumPy notices, the CPython license, and Microsoft CRT terms. Source archives for `num2words`, `certifi`, and `tqdm` accompany unpacked, replaceable modules. Public release still needs confirmation for the underlying Misaki lexicons, distributor rights to the Microsoft DLLs, and native binary notices and source obligations. CPython 3.10.11 is the pinned Windows embeddable reference. Use a serviced runtime and review the bundled OpenSSL version before a public release. [Third-party notices](../../THIRD_PARTY_NOTICES.md#poc-03-local-distribution).

## 5. Validation results

### Distribution and performance

The local final archive is `output/distribution/commentary-lab-win-x64-poc03.zip`. It occupies 404,966,685 bytes and extracts to 650,337,085 bytes. The pinned models and voice packs account for 324.40 MiB. Private Python and app-local native runtime files occupy 16.51 MiB. Packaged dependencies and language resources occupy 278.03 MiB. SHA-256 of the final ZIP is `f9aebd6d5b1c438804564040c6079dd8bd5931a3fb17ff54509dbcc271393ce9`.

| Metric | POC 03 median | POC 02 comparison |
|---|---:|---:|
| Cold process to starting | 0.069 s | Unmeasured |
| Model initialization | 0.872 s | 0.752 s |
| Cold process to readiness | 3.071 s | Unmeasured |
| First short request to playable WAV | 0.499 s after readiness | 1.505 s to render, including lazy preparation of the American frontend |
| Warm single-call render | 2.042 s | 1.894 s |
| Warm dynamic combined render | 2.273 s | 2.065 s |
| Warm dynamic combined to playable WAV | 2.280 s | Unmeasured |
| Idle and peak working set | 632.81 / 1,075.63 MiB | 974.85 MiB peak |
| Working set after 25 requests | 1,072.41 MiB | Unmeasured |
| Graceful shutdown | 0.152 s | Unmeasured |

The final bundle was measured across three launches with five measured runs per warm case per launch. Each process's combined-case working set varied by at most 1.31 MiB over the final five passes. ONNX CPU thread use, intervals, durations, RTF, and alternative graph sizes are in the [benchmark report](../benchmarks/2026-12-06-standalone-runtime-cpu.md).

### Audio regression

The [listening package](../../output/README.md) is at `output/audio/poc-03/index.html`. It pairs 104 POC 02 references with 104 standalone outputs across four voices, seven profiles, rate and punctuation controls, a pronunciation override, and explicit dynamic segmentation. Every pair matched in WAV bytes, PCM SHA-256, phonemes, selected voice, frame counts, and pause spans. Comparison checks validated signal, native format and zero-valued inserted silence. The rate-controlled takes matched their respective speed conditions. Twelve repeated cases across neutral, annotated pronunciation and combined pacing reproduced the same WAV bytes and phoneme chunks. Two frames reached a PCM rail in the matched `bf_emma` conversational take, as in POC 02. The other 103 takes had no rail frames. The listening page supports a human review of perceived quality.

### Commands and outcomes

Commands below assume the pinned development environment. The `python` executable is `.\.venv\Scripts\python.exe`.

| Command or procedure | Result |
|---|---|
| `python -m pip check` and `python scripts/download_kokoro.py --verify-only` | No broken requirements and all 30 model assets verified. |
| `python -m scripts.build_runtime fetch` | Verified the pinned build inputs. The first PyPI sdist preparation attempt could not identify the tqdm version without build tooling. Fetching the official release archive by its pinned URL and checksum succeeded. Docopt's legacy install listed source files absent from site-packages, so the builder uses its verified upstream module and MIT text. |
| `python -m scripts.build_runtime build --output output/distribution/commentary-lab-win-x64-poc03` and `python -m scripts.build_runtime verify --output output/distribution/commentary-lab-win-x64-poc03` | Created the extracted directory and ZIP. Verified 6,031 installed file hashes and the file inventory. The Microsoft installer administrative extraction returned status 1603 during exploration. The repeatable build extracts the pinned CABs with `expand.exe`. |
| `python -m scripts.build_runtime build --output output/distribution/reproduction/commentary-lab-win-x64-poc03` and `Get-FileHash` on both final ZIPs | The independently assembled ZIPs have identical SHA-256 values. |
| `python -m scripts.benchmark_runtime --bundle output/distribution/commentary-lab-win-x64-poc03 --output output/benchmarks/poc-03-final-$run.json` for `$run` in 1 through 3 | Recorded CPU latency, working sets, startup, shutdown and size for the final ZIP. [Benchmark report](../benchmarks/2026-12-06-standalone-runtime-cpu.md). |
| `python -m scripts.validate_runtime --archive output/distribution/commentary-lab-win-x64-poc03.zip` | Verified startup under a non-elevated token with isolated module paths, System32-only PATH, no development environment variables, and a separate temporary working directory. Ran from a path containing spaces, accented characters and Japanese text with Windows ACLs denying writes. The first probe used a generic write denial that also blocked execution. The corrected probe denies write and delete operations without blocking read and execute. |
| Same isolation probe | Verified app-local CPython and three C++ runtime DLLs loaded by the process. A Python audit hook rejected DNS and external socket operations. Readiness, voice discovery, CRLF/UTF-8 input, invalid request recovery, repeated synthesis, FIFO completion, shutdown with pending requests, unchanged installed files, and missing and corrupt model assets passed. |
| `dotnet build examples/runtime-csharp/RuntimeExample.csproj --nologo` and `dotnet run --no-build --project examples/runtime-csharp/RuntimeExample.csproj -- output/distribution/commentary-lab-win-x64-poc03 output/audio/poc-03-csharp.wav` | Built without warnings or errors. The C# host discovered 28 voices and asynchronously received 134,444 WAV bytes before graceful exit. |
| `python -m scripts.evaluate_expression verify`, `python -m scripts.runtime_regression samples --bundle output/distribution/commentary-lab-win-x64-poc03`, and `python -m scripts.runtime_regression verify` | Verified the 104 references, generated 104 matched standalone takes and checked the listening page references and the paired WAVs. Windows `System.Media.SoundPlayer.Load()` loaded all 208 pair files. |
| `python -m unittest discover -s tests -v` | All 17 tests passed, including the 12 existing tests and five new offline protocol and integrity tests. |

The available machine is the development Windows host. Hyper-V VM enumeration failed in the session and no usable clean guest was available. The PATH, ACL, native-module and Python network probes test isolation on this host. They leave genuine clean-machine and OS-level network-disconnection validation outstanding.

## 6. Known limitations

- English only, CPU only, one worker connection per process, and whole-request WAV delivery. Active cancellation waits for the current model operation. Large requests and slow reads can increase buffering. The protocol expects the parent to drain both output streams.
- The resource measurements cover three short runs with recurring input shapes. Long-running memory behavior and concurrent host workloads remain unverified.
- Only the reference FP32 graph was executed. Smaller published graph variants are candidates for isolated benchmarks followed by matched human listening.
- No package was published. The test corpus verifies parity on the measured host and inputs. It does not evaluate listener preference or every possible pronunciation.

## 7. Outstanding questions

Can the redistribution review resolve lexicon provenance and document all native-source obligations? Which serviced private Python version preserves the validated Windows wheels? Which listening and latency targets justify streaming or a smaller graph?

## 8. Recommended next phase

Qualify the bundle on a standard-user Windows VM with networking disabled and no developer runtime installed. Resolve redistribution obligations and update the private interpreter. Then use the established FP32 listening and benchmark corpus to evaluate smaller graphs and first-playable-audio improvements.
