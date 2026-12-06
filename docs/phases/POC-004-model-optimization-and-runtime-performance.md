# POC 04 – Model Optimization and Runtime Performance

## 1. Executive summary

The Windows x64 worker supports explicit model selection and three optional CPU execution profiles. FP32 remains the reference and default. The trimmed ZIP is 4.08 MiB smaller than POC 03. Performance used 32% less CPU for the long FP32 benchmark at similar median latency. Balanced skipped 275 of 2,700 scheduled synthetic host slots, compared with 1,019 with the default. The reference and Balanced workers each completed 515 synthesis jobs during the sustained tests. The local identified and blind comparisons contain 288 WAVs across FP32 and five alternatives. [Benchmark report](../benchmarks/2026-12-06-kokoro-runtime-optimization.md).

## 2. Initial state

POC 03 delivered an offline CPU worker, private Python, asynchronous C# integration, one persistent Kokoro FP32 session, and complete mono 24 kHz PCM16 WAV responses over JSON Lines. Its ZIP measured 386.21 MiB compressed and 620.21 MiB extracted. Its short benchmark measured startup, latency, and memory over three launches. POC 02 provided the expression review cases and prioritized `am_michael` and `bm_george`, with `bf_emma` and `af_heart` available for comparison. [POC 03 report](POC-003-standalone-runtime-and-distribution.md), [POC 02 report](POC-002-voice-expression-and-emotional-variation.md).

## 3. Work performed

- Added the [experimental model checksums](../../scripts/kokoro-variants-sha256.txt) and extended the [asset downloader](../../scripts/download_kokoro.py) with explicit variant download and offline verification.
- Updated the [provider](../../src/commentary_lab/kokoro.py), [worker](../../src/commentary_lab/worker.py), and [builder](../../scripts/build_runtime.py) with CPU session options, selected-graph verification, single-graph candidate archives, optional upstream test-suite trimming, and reduced copying in PCM conversion.
- Added the [model, CPU, and host benchmark](../../scripts/benchmark_optimization.py), [footprint probe](../../scripts/runtime_footprint.py), [sustained-run harness](../../scripts/runtime_stability.py), and [listening comparison generator](../../scripts/optimization_review.py). Extended the [benchmark counters](../../scripts/benchmark_runtime.py), [runtime client](../../scripts/runtime_client.py), and [standalone validation](../../scripts/validate_runtime.py).
- Extended the [provider tests](../../tests/test_kokoro.py) and [runtime tests](../../tests/test_runtime.py). Updated the [README](../../README.md), [architecture](../architecture/overview.md), [protocol launch documentation](../architecture/runtime-protocol.md), [model instructions](../../models/README.md), [output instructions](../../output/README.md), [changelog](../../CHANGELOG.md), [third-party notices](../../THIRD_PARTY_NOTICES.md), and both report indexes. No tracked files were deleted.
- Generated local ZIPs, identified and blind playback pages, WAVs, and JSON measurements under `output/`.

## 4. Decisions

### Provider and distribution

Keep the POC 03 FP32 baseline as the starting configuration for any host. Allow a host to opt into CPU presets before worker startup. Model selection uses one verified graph with the existing tokenizer and style packs. Keep a separate FP32 archive for fallback. The build remains deterministic from local pinned inputs and defaults to including the complete approved dependency files.

The optional trim removes selected upstream test resources from NumPy, spaCy, SymPy, and Thinc. The dependency inventory, licenses, and collected source archives remain. Release the worker's previous WAV and Base64 buffers after sending a terminal response. Keep complete in-memory WAV delivery and the v1 transport.

### Private Python and licensing

The packaged Python 3.10.11 is the last official Windows binary release of its series. Python 3.10 reached end of life in October 2026. A pinned Windows x64 wheel resolution for CPython 3.13 stopped at Misaki 0.9.4, whose package metadata requires Python below 3.13. The same probe found matching Windows x64 wheels for all 47 packages queried for CPython 3.12. The two other packages in the runtime inventory use the cached English tagger wheel and Docopt source. Official 3.12 Windows binaries end at 3.12.10. Subsequent security fixes ship as source. A maintained 3.12 build needs a pinned Windows build procedure and regression qualification. The POC retains 3.10.11 for local comparisons. [Python 3.10.11 release](https://www.python.org/downloads/release/python-31011/), [Python support update](https://blog.python.org/2026/10/python-31022-31117/), [Python 3.13.17 release](https://www.python.org/downloads/release/python-31317/), [Misaki metadata](https://pypi.org/project/misaki/0.9.4/).

Use the worker with a trusted local parent, verified model files, and private redirected pipes. The clean-machine check could not run because Hyper-V inventory access was denied and Windows Sandbox was unavailable. The isolated local run covers app-local DLL resolution under a read-only install and a reduced PATH. Microsoft redistribution rights, English dictionary provenance, and bundled binary notice and corresponding-source duties require resolution before publishing an archive. [Third-party notices](../../THIRD_PARTY_NOTICES.md#poc-04-experimental-model-exports).

## 5. Validation results

The [benchmark report](../benchmarks/2026-12-06-kokoro-runtime-optimization.md) records the inputs, timings, methodology, and scope. Raw measurements and audio are local. Listening begins at `output/audio/poc-04/index.html` or `output/audio/poc-04/blind.html`.

The trimmed FP32 ZIP is 382.13 MiB compressed and 602.94 MiB extracted. It omits 1,615 upstream test files compared with the full package. All 104 expression regression WAVs were byte-identical to their POC 02 inputs. The build remains suitable for offline local testing. The project's current default uses the same FP32 graph and CPU startup configuration as POC 03.

### Consolidated comparison

The model screen measured the default CPU configuration for each graph. The Balanced and Performance rows use the separate FP32 CPU sweep. Startup in this table means time to readiness in a new worker. Synthesis numbers are host-playable warm medians. CPU time is for the warm long case. Working sets are median per-launch idle and peak values.

| Model and settings | Model (MiB) | ZIP / extracted (MiB) | Ready (s) | Warm short / long (s) | Long CPU (s) | Idle / peak (MiB) | Sustained validation |
|---|---:|---:|---:|---:|---:|---:|---|
| FP32, default | 310.45 | 382.13 / 602.94 | 5.99 | 0.85 / 4.92 | 18.27 | 633 / 1,114 | 515 completions in 30:00 |
| FP32, Low Impact | 310.45 | 382.13 / 602.94 | 5.41 | 1.83 / 9.73 | 9.65 | 632 / 1,113 | CPU and host sweep |
| FP32, Balanced | 310.45 | 382.13 / 602.94 | 4.87 | 1.23 / 6.41 | 10.48 | 633 / 1,113 | 515 completions in 31:54 |
| FP32, Performance | 310.45 | 382.13 / 602.94 | 4.93 | 0.79 / 4.10 | 11.27 | 633 / 1,113 | CPU and host sweep |
| Q4 matmul | 291.08 | 364.21 / 583.57 | 4.93 | 0.99 / 5.05 | 17.77 | 643 / 1,123 | Timed and compatibility corpus |
| UINT8 mixed | 169.24 | 243.69 / 461.73 | 5.51 | 0.93 / 4.71 | 16.76 | 498 / 949 | Timed and compatibility corpus |
| UINT8/FP16 | 108.92 | 187.31 / 401.41 | 6.30 | 0.89 / 5.10 | 18.43 | 537 / 908 | Timed and compatibility corpus |
| INT8 | 88.08 | 154.68 / 380.57 | 5.40 | 3.02 / 15.42 | 50.83 | 417 / 868 | Timed and compatibility corpus |
| Q8/FP16, graph passes disabled | 82.05 | 148.94 / 374.54 | 3.25 | 1.53 / 7.86 | 10.48 | 431 / 689 | Follow-up and compatibility corpus |

FP16 and Q4/FP16 encountered numerical failures and remain outside the candidate ZIP comparison. Q8/FP16 requires an explicit graph configuration. Two standalone follow-up launches completed with `--graph disabled --no-spin`. The full model matrix and direct probe results are in the [benchmark report](../benchmarks/2026-12-06-kokoro-runtime-optimization.md#model-compatibility).

The two UINT8 builds reduce the local ZIP by 138.44 and 194.82 MiB and the measured peak working set by about 165 and 206 MiB respectively. Q4 produced little footprint benefit. INT8 had a 1.23 warm long-request RTF in the screen. Q8/FP16 produced the smallest local ZIP and lowest observed peak working set in its separate follow-up. Its deployment would require preserving and qualifying the explicit CPU settings that allow it to run. Adoption of any candidate requires listening approval and its own sustained validation with the target workload.

### Commands and outcomes

The commands use `.\.venv\Scripts\python.exe` as `python`. Paths here are relative to the repository root.

| Commands | Outcome |
|---|---|
| `python scripts/download_kokoro.py --variants` and `python scripts/download_kokoro.py --variants --verify-only` | Verified all 37 downloaded or pre-existing ONNX, tokenizer, and voice assets against the pinned checksums. The direct sandbox network probe failed. The authorized downloader completed and all later checks were local. |
| `python -m unittest discover -s tests -v`, `python -m pip check`, `python -m compileall -q src scripts tests`, and `git diff --check` | All 20 offline tests passed. Dependency, syntax, and whitespace checks passed. |
| `python -m scripts.runtime_regression samples --bundle output/distribution/commentary-lab-win-x64-poc04-trimmed --output output/audio/poc-04-fp32-regression` | Verified 104 voice, phoneme, pause, and WAV pairs. All 104 WAVs were byte-identical. |
| `python -m scripts.build_runtime build --trim-tests --output output/distribution/commentary-lab-win-x64-poc04-final`, the same build with `--output output/distribution/reproduction/commentary-lab-win-x64-poc04-final`, and `python -m scripts.build_runtime verify --output output/distribution/commentary-lab-win-x64-poc04-final` | Verified 4,416 installed file hashes. Both ZIPs have SHA-256 `106b5e0d15e7c8712f8969d00a08f00024468325a64bbed12432322660afee92`. |
| `python -m scripts.validate_runtime --archive output/distribution/commentary-lab-win-x64-poc04-final.zip --output output/benchmarks/poc-04/isolation-final.json` | Passed isolated execution from a spaced Unicode path with a read-only install, an empty separate working directory, a System32-only PATH, and a Python network audit hook. Verified app-local DLLs, FIFO shutdown, UTF-8 requests, and asset rejection. The same probe passed on the Q4, INT8, UINT8, and UINT8/FP16 ZIPs. |
| `dotnet run --no-restore --project examples/runtime-csharp/RuntimeExample.csproj -- $runtime output/audio/poc-04-csharp.wav` with `$runtime` set to the extracted final FP32 build | Reported all 28 voices and received 134,444 WAV bytes asynchronously. |
| `python -m scripts.runtime_footprint --model model_q8f16.onnx --graph disabled --output output/benchmarks/poc-04/q8f16-graph-disabled.json` | The model initialized and produced finite short and medium WAV samples in the direct probe. The long native request exceeded the 45-second per-stage deadline. |
| `python -m scripts.runtime_footprint --model model_q8f16.onnx --graph disabled --inference-timeout 45 --output output/benchmarks/poc-04/q8f16-graph-disabled-repeat.json` | Completed all 12 direct cases with finite waveform samples on repeat. |
| `python -m scripts.benchmark_optimization models --bundle output/distribution/commentary-lab-win-x64-poc04-final --model model_q8f16.onnx --cpu disabled --launches 2 --repeats 1 --warmups 0 --output output/benchmarks/poc-04/q8f16-standalone-disabled.json` | Both standalone launches completed with graph optimization and spinning disabled. |
| `python -m scripts.validate_runtime --archive output/distribution/poc-04-models/model_q8f16.zip --worker-arg=--graph --worker-arg=disabled --worker-arg=--no-spin --output output/benchmarks/poc-04/isolation-model_q8f16.json` | The Q8/FP16 ZIP passed the isolated startup, synthesis, queue, and integrity probes with explicit CPU settings. |
| `python -m scripts.runtime_stability --bundle output/distribution/commentary-lab-win-x64-poc03 --output output/benchmarks/poc-04/stability-reference.json` | 1,800.23 s, 500 timed and 15 queued completions, no unexpected failures, clean shutdown. |
| `python -m scripts.runtime_stability --bundle output/distribution/commentary-lab-win-x64-poc04-trimmed --output output/benchmarks/poc-04/stability-balanced.json --worker-arg=--cpu-profile --worker-arg=balanced` | 1,913.85 s, 500 timed and 15 queued completions, no unexpected failures, clean shutdown. |
| `python -m scripts.optimization_review samples --bundle output/distribution/commentary-lab-win-x64-poc04-trimmed`, `python -m scripts.optimization_review samples --bundle output/distribution/commentary-lab-win-x64-poc04-final --extend --model model_q8f16.onnx`, and `python -m scripts.optimization_review verify` | Verified both review pages and 288 WAVs. Windows `System.Media.SoundPlayer.Load()` loaded all 288 WAVs. The FP16 and Q4/FP16 listening failures are recorded in the guide. The Q8/FP16 follow-up used explicit CPU settings after its full-optimization failure. |
| `python -m pip --disable-pip-version-check download --index-url https://pypi.org/simple --no-deps --only-binary=:all: --platform win_amd64 --implementation cp --python-version 3.13 --abi cp313 --dest output/poc-04-python313/wheels @pins` | Resolver stopped at the pinned Misaki 0.9.4 Python version requirement. |
| Same command with `--python-version 3.12 --abi cp312 --dest output/poc-04-python312/wheels` | Downloaded the exact Windows-compatible wheels for the 47 requested pins. This checked artifact availability. |

For the wheel probes, `@pins` is the name and version list from the built runtime's `runtime-packages.json`, excluding `docopt` and `en-core-web-sm`. The pinned project and runtime build still target CPython 3.10.

## 6. Known limitations

- The results cover one Windows machine, one ONNX Runtime version, and a synthetic host. Engine and host timing on other hardware remain to be measured.
- The runtime uses a whole-request WAV result and cooperative cancellation between inference chunks. Progressive delivery would need separate protocol and host work.
- The objective audio checks establish file validity and detect changes in silence, levels, and duration. Perceived equivalence and rendered pronunciation still require a listener.
- Clean Windows VM validation and the required redistribution review are outstanding.

## 7. Outstanding questions

- Which exports sound acceptable on the maintainer's playback setup, especially for expressive delivery and pronunciation?
- Which CPU preset best fits the real host's frame budget?
- Which serviced, reproducible private interpreter and dependency set should replace the local 3.10 prototype?

## 8. Recommended next phase

After maintainer review, prototype deterministic commentary orchestration with predefined templates, placeholders, variation selection, priorities, and contextual scheduling. Keep generated text tied to caller-provided structure and defer AI-based text generation.
