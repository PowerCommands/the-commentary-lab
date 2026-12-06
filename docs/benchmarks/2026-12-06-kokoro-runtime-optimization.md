# Kokoro-82M model and CPU optimization on Windows

## Purpose and environment

Compare CPU latency, resource use, audio compatibility, and coexistence through the POC 03 standalone worker. Runs use the CPU execution provider on a Core i9-12900KF with 24 logical processors and 64 GiB installed RAM. The machine runs Windows x64 26H2 build 26300.9974. The worker uses CPython 3.10.11, ONNX Runtime 1.23.0, NumPy 2.2.6, Misaki 0.9.4, spaCy 3.8.11, and the English tagger 3.8.0. The installed RTX 5090 was idle for synthesis. The raw run headers record the full package inventory. [POC 03 measurements](2026-12-06-standalone-runtime-cpu.md), [pinned packages](../../constraints-windows.txt).

The FP32 graph and all seven experimental exports share the publisher revision `1939ad2a8e416c0acfeecc08a694d14ef25f2231`. Each worker verifies one graph and the shared tokenizer and English voice packs before session initialization. Raw benchmark files include the selected graph SHA-256. [Publisher](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231/onnx), [reference checksums](../../scripts/kokoro-sha256.txt), [experimental checksums](../../scripts/kokoro-variants-sha256.txt).

## Method

| Case | Voice and input |
|---|---|
| Cold and warm short | `af_heart` at 1.00× reading the POC 01 final-bell line |
| Warm long | `am_michael` at 1.00× reading the POC 01 sports passage |
| Warm combined | `bm_george` reading the four POC 02 segments with rates 0.97×, 1.04×, 1.13×, and 0.96×, 120 and 500 ms pauses, and 5 ms fades |
| Compatibility stress | The POC 01 short, medium, and concatenated long texts across all four review voices |
| Sustained operation | The POC 01 short and concatenated long texts across all four voices |

The tracked inputs are in the [POC 01 evaluator](../../scripts/evaluate_kokoro.py) and [POC 02 corpus](../../scripts/expression_cases.py).

The harness starts a fresh process for each trial. The order reverses on alternate passes. Cold startup ends at `starting`. Ready time includes hashing, session initialization, and English frontend preparation. The worker reports the first internal ONNX chunk and completion of WAV encoding. Host playable latency extends through JSON parsing and Base64 decoding. RTF is playable latency divided by audio duration. Windows reports resident working set, process peak resident set, private committed bytes, kernel plus user CPU seconds, and open handles. A value of 1.0 logical CPU equivalent represents one fully occupied logical processor over the request interval. The post-run idle interval measures cumulative CPU over one second after work stops. Filesystem caches are left in place.

The synthetic host runs independently at 60 Hz. Each frame applies 12,000 deterministic integer updates. The controlled case pins both processes to Windows logical CPUs 0–3. The host records compute time, scheduled start delay, and scheduled-to-completion time. A frame misses its budget when completion is more than 16.67 ms after its scheduled start. The host then skips expired slots before scheduling the next frame. The loaded run feeds the same short, long, and combined requests continuously with one in flight. CPU affinity and the fixed work make this a contention probe. A game engine's main thread, job system, rendering, and scheduling policy require separate tests.

The stability harness paces bursts of 10 across 1,800 seconds, cycles voices, and makes every seventh request long. It samples memory and CPU between bursts and checks full-queue rejection, FIFO completion, health during synthesis, queued cancellation, and active cancellation every 100 requests. Identical audio settings recur by design. Future workloads can exercise more input shapes and longer idle periods.

## Reproduction

Run from the repository root with the [CPU development environment and local assets](../../README.md#poc-04-runtime-optimization). The scripts write machine-specific data and diagnostics to the ignored `output/` directory.

```powershell
.\.venv\Scripts\python.exe -m scripts.benchmark_optimization models --launches 2 --repeats 3 --output output/benchmarks/poc-04/models-final.json
.\.venv\Scripts\python.exe -m scripts.benchmark_optimization cpu --launches 2 --repeats 4
.\.venv\Scripts\python.exe -m scripts.benchmark_optimization host --bundle output/distribution/commentary-lab-win-x64-poc04-final --launches 3 --repeats 1 --warmups 0 --host-seconds 15 --cpu reference --cpu one --cpu two --cpu four --cpu eight-spin --output output/benchmarks/poc-04/host-final.json
.\.venv\Scripts\python.exe -m scripts.runtime_stability --bundle output/distribution/commentary-lab-win-x64-poc03 --output output/benchmarks/poc-04/stability-reference.json
.\.venv\Scripts\python.exe -m scripts.runtime_stability --bundle output/distribution/commentary-lab-win-x64-poc04-trimmed --output output/benchmarks/poc-04/stability-balanced.json --worker-arg=--cpu-profile --worker-arg=balanced
.\.venv\Scripts\python.exe -m scripts.optimization_review samples --bundle output/distribution/commentary-lab-win-x64-poc04-trimmed
.\.venv\Scripts\python.exe -m scripts.optimization_review verify
```

Pass repeated `--model` arguments to `python -m scripts.runtime_footprint` to run the direct tensor and memory probe across exports. Pass an extracted bundle and its sibling ZIP through `--bundle`, and repeat that flag to compare additional package layouts. The probe allows 45 seconds for each startup stage. It allows 120 seconds per synthesis call by default, configurable via `--inference-timeout`.

Each sweep uses one warm-up per condition per launch. The tables report medians and ranges for the small synthesis samples. Host percentiles use nearest rank over raw frame timings. Model readiness or synthesis errors remain in the raw results.

## Model compatibility

The review records native PCM parameters, exact inserted pause frames, per-segment durations, leading and trailing signal boundaries at −60 dBFS, levels, PCM rail counts, and same-worker repeatability. The review also compares the phoneme strings and segment lengths with FP32. Byte identity between exports is unnecessary. Human listening is required to assess naturalness, pronunciation as rendered, and expressive delivery.

| Published export | Model MiB | CPU outcome |
|---|---:|---|
| FP32 `model.onnx` | 310.45 | Reference. Completed the timed cases and direct four-voice stress corpus. |
| FP16 `model_fp16.onnx` | 155.67 | Completed the shorter timed cases. The original long passage produced non-finite frames for `am_michael` and `bm_george`. The matched listening run rejected the export. |
| Q4 matmul `model_q4.onnx` | 291.08 | Completed the timed cases and direct four-voice stress corpus. |
| Q4/FP16 `model_q4f16.onnx` | 147.43 | The first timed short request failed on both launches. Seven direct voice and passage combinations produced non-finite samples. |
| Q8/FP16 `model_q8f16.onnx` | 82.05 | One readiness timeout and one process exit with status `0xC0000005` under full optimization. With graph optimization disabled, the first direct probe timed out on the long `am_michael` request. A repeat completed all 12 direct cases with finite samples. |
| INT8 `model_quantized.onnx` | 88.08 | Completed the timed cases and direct four-voice stress corpus. Warm RTF was above 1.0 for all three timed cases on this machine. |
| UINT8 mixed `model_uint8.onnx` | 169.24 | Completed the timed cases and direct four-voice stress corpus. |
| UINT8/FP16 `model_uint8f16.onnx` | 108.92 | Completed the timed cases and direct four-voice stress corpus. |

The initialized sessions in the compatibility probe accept the existing `input_ids` INT64 tensor, the FLOAT voice-style and speed tensors, and return a FLOAT waveform. Successful audio renders used the existing tokenizer and `.bin` voices. The failures above were numerical or process-level failures. The probes did not identify a specific unsupported operator.

The model screen used four intra-op threads, sequential execution, full graph optimization, and spinning, with two launches and six measured calls per condition for successful rows. Resolve comparisons within this sweep. Some trials overlapped other evaluation work on the same machine. Windows scheduling and CPU frequency contribute to the ranges.

| Export | Startup / model load / ready (s) | First short (s) | Warm short (s) | Warm long (s) | Long CPU / RTF | Idle / warmed / peak working set (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 0.09 / 1.73 / 5.99 | 1.01 | 0.85 (0.68–1.33) | 4.92 (3.80–6.07) | 18.27 s / 0.39 | 633 / 1,110 / 1,114 |
| FP16, shorter cases only | 0.10 / 2.44 / 6.14 | 0.89 | 0.80 (0.66–1.20) | 5.14 (3.55–6.56) | 18.43 s / 0.41 | 729 / 1,140 / 1,144 |
| Q4 | 0.11 / 1.29 / 4.93 | 0.96 | 0.99 (0.77–1.76) | 5.05 (3.73–6.30) | 17.77 s / 0.40 | 643 / 1,119 / 1,123 |
| INT8 | 0.12 / 1.51 / 5.40 | 3.08 | 3.02 (2.57–3.34) | 15.42 (14.39–16.16) | 50.83 s / 1.23 | 417 / 865 / 868 |
| UINT8 mixed | 0.12 / 1.76 / 5.51 | 1.05 | 0.93 (0.82–1.31) | 4.71 (4.23–6.00) | 16.76 s / 0.37 | 498 / 945 / 949 |
| UINT8/FP16 | 0.11 / 2.85 / 6.30 | 0.86 | 0.89 (0.75–1.06) | 5.10 (4.41–5.88) | 18.43 s / 0.40 | 537 / 904 / 908 |

For FP32, median verification time was 0.37 s and English initialization took 3.80 s. The separate timing fields identify the stage affected by a change in model or CPU configuration.

The Q8/FP16 follow-up used four intra-op threads, sequential execution, disabled graph optimization, and disabled spinning. Both standalone launches completed. Median startup, model load, and readiness were 0.07, 1.17, and 3.25 s. The first short request took 1.57 s. Two warm observations per condition gave medians of 1.53 s short, 7.86 s long, and 7.98 s combined. The long request used 10.48 CPU seconds at 0.63 RTF. Its ready, warmed, and peak working sets were 431, 687, and 689 MiB. This follow-up ran after most of the other matrix work had finished and establishes an explicit CPU configuration for local experiments.

```powershell
.\.venv\Scripts\python.exe -m scripts.benchmark_optimization models --bundle output/distribution/commentary-lab-win-x64-poc04-final --model model_q8f16.onnx --cpu disabled --launches 2 --repeats 1 --warmups 0 --output output/benchmarks/poc-04/q8f16-standalone-disabled.json
```

| FP32 warm case | First internal waveform (s) | WAV encoded (s) | Host playable (s) | CPU seconds / logical CPU equivalents |
|---|---:|---:|---:|---:|
| Short | 0.85 | 0.85 | 0.85 | 3.21 / 3.73 |
| Long | 4.91 | 4.91 | 4.92 | 18.27 / 3.73 |
| Combined | 1.51 | 4.67 | 4.68 | 17.99 / 3.83 |

### Objective audio checks

The identified and blind review pages contain 288 WAVs. The 12 passages include neutral and conversational presentation, excitement, urgency, dramatic emphasis, statistical language, a short reaction, a longer presentation, explicit pauses, dynamic pacing, and an IPA pronunciation override. Each passage uses `am_michael`, `bm_george`, `bf_emma`, and `af_heart` across six exports. Q8/FP16 uses disabled graph optimization and spinning. The blind page shuffles take order per passage and voice and reveals identities on request.

| Export | Takes | Matches to the FP32 phoneme strings | Same-worker byte-identical repeats | Duration change vs FP32 (s) | Median RMS (dBFS) | PCM rail frames |
|---|---:|---:|---:|---:|---:|---:|
| FP32 | 48 | 48 | 12 / 12 | 0.000 | −22.11 | 2 |
| Q4 | 48 | 48 | 12 / 12 | −0.225 to +0.275 | −22.10 | 1 |
| INT8 | 48 | 48 | 12 / 12 | −0.125 to +0.275 | −22.19 | 0 |
| UINT8 mixed | 48 | 48 | 12 / 12 | −0.075 to +0.450 | −22.15 | 3 |
| UINT8/FP16 | 48 | 48 | 12 / 12 | −0.025 to +0.500 | −22.85 | 0 |
| Q8/FP16, graph passes disabled | 48 | 48 | 12 / 12 | −0.125 to +0.225 | −22.15 | 1 |

All 288 WAVs were valid mono 24 kHz PCM16. All 72 segmented takes had exact inserted silence at the specified joins. The shortest segment relative to its FP32 match was 94.7% of the reference length (Q4). The longest was 105.2% (UINT8/FP16). Those length checks flag gross timing changes. They cannot establish that every word is intelligible. The few PCM samples at a rail are potential clipping indicators. The guide stores per-segment leading and trailing silence measurements and per-file peak and RMS levels.

## CPU scheduling and coexistence

ONNX Runtime exposes sequential and parallel graph execution, separate intra- and inter-operation thread counts, graph optimization levels, and thread spinning. The test matrix holds the model and corpus fixed. The sequential conditions sweep one, two, four, six, and eight threads. Additional conditions vary spinning, inter-operation scheduling, and graph passes. [ONNX Runtime thread controls](https://onnxruntime.ai/docs/performance/tune-performance/threading.html).

### CPU scheduling sweep

The three named profiles use sequential scheduling and full graph optimization. They disable spinning. Low Impact uses one intra-op thread for the smallest observed CPU demand. Balanced uses two as a starting point for a host that needs CPU headroom. Performance uses four for shorter synthesis than Balanced. Six and eight threads are available for explicit evaluation. The original four-thread spinning configuration remains the no-argument default for compatibility.

There were two independent launches and eight warm measurements per condition. CPU times include ONNX Runtime threads. Reported latencies are median and min–max in seconds.

| CPU scheduling | Warm short | Warm long | Warm combined | Long CPU seconds | Long logical CPU equivalents | Idle CPU seconds in 1 s |
|---|---:|---:|---:|---:|---:|---:|
| 4 threads, spinning, reference | 0.74 (0.56–0.82) | 4.20 (3.17–4.39) | 4.10 (3.68–4.28) | 16.50 | 3.92 | 1.05 |
| 1 thread | 1.83 (1.33–1.98) | 9.73 (7.14–10.96) | 10.04 (7.27–10.94) | 9.65 | 0.99 | 0.00 |
| 2 threads | 1.23 (0.77–1.73) | 6.41 (4.19–9.00) | 6.58 (4.13–8.64) | 10.48 | 1.71 | 0.00 |
| 4 threads | 0.79 (0.53–1.03) | 4.10 (2.90–5.94) | 4.25 (2.85–5.71) | 11.27 | 2.91 | 0.00 |
| 6 threads | 0.68 (0.47–0.83) | 3.83 (2.48–4.90) | 3.80 (3.16–4.73) | 14.70 | 3.91 | 0.00 |
| 8 threads | 0.73 (0.47–0.88) | 3.70 (2.43–4.81) | 3.83 (2.42–4.62) | 16.09 | 4.54 | 0.00 |
| 8 threads, spinning | 0.77 (0.53–1.04) | 3.97 (2.73–5.37) | 4.01 (2.79–5.24) | 27.85 | 7.22 | 2.39 |
| Parallel, 2 intra-op and 2 inter-op | 1.39 (1.10–1.75) | 7.51 (6.01–9.02) | 7.20 (6.11–9.11) | 19.40 | 2.70 | 0.00 |
| 4 threads, basic graph passes | 0.90 (0.75–1.00) | 4.51 (4.27–4.88) | 4.77 (4.20–5.41) | 13.62 | 2.99 | 0.00 |
| 4 threads, extended graph passes | 0.87 (0.61–0.92) | 4.45 (3.31–4.86) | 4.92 (3.98–5.41) | 12.99 | 2.91 | 0.00 |
| 4 threads, graph passes disabled | 0.92 (0.81–1.09) | 5.01 (4.34–5.40) | 5.12 (4.41–5.45) | 13.33 | 2.82 | 0.00 |

Moving from four spinning threads to four non-spinning threads saved 32% of measured long-request CPU time with similar median latency and overlapping ranges. The six- and eight-thread non-spinning cases reduced the long median by a further 0.27 and 0.40 s while consuming 3.43 and 4.82 more CPU seconds. On the 24-logical-processor machine, the median long request accounted for roughly 16% of available CPU time with the default, 7% with Balanced, and 12% with Performance. These rates are for the worker process and exclude the host.

Parallel execution used two intra-op and two inter-op threads. It reduced measured peak memory from about 1,113 to 871 MiB on the timed corpus and increased the warm long latency and CPU consumption. The reduced graph optimization conditions were slower than sequential full optimization with four threads and spinning disabled. Unused parallel settings remain available for testing under other workloads.

### Synthetic host

Each condition ran three 15-second windows with the same four-logical-CPU affinity mask for both processes. Each condition planned 2,700 frame slots. Percentiles use executed frames. The completion delay is measured from the frame's intended start. Skipped slots are tracked separately.

| Worker scheduling | Compute p50 / p95 / p99 (ms) | Completion p50 / p95 / p99 (ms) | Executed / late / skipped slots | Loaded short / long playable median (s) | Loaded long CPU median (s) |
|---|---:|---:|---:|---:|---:|
| Host only | 1.29 / 4.60 / 14.33 | 10.69 / 30.98 / 63.19 | 2,165 / 370 / 535 | — | — |
| Default, four spinning | 2.06 / 5.24 / 19.76 | 16.98 / 37.80 / 53.80 | 1,681 / 863 / 1,019 | 0.85 / 4.37 | 16.41 |
| Low Impact | 1.74 / 2.32 / 2.71 | 9.67 / 17.33 / 22.49 | 2,504 / 196 / 196 | 1.57 / 8.34 | 7.89 |
| Balanced | 2.02 / 3.14 / 8.35 | 10.16 / 18.74 / 25.88 | 2,425 / 275 / 275 | 1.02 / 5.26 | 8.90 |
| Performance | 2.12 / 9.47 / 18.16 | 12.69 / 25.72 / 33.66 | 2,101 / 576 / 599 | 0.84 / 4.45 | 12.52 |
| Eight spinning threads | 1.66 / 2.14 / 18.23 | 28.03 / 67.91 / 86.72 | 1,131 / 896 / 1,569 | 2.47 / 9.88 | 37.84 |

The host peaked at 22.7–22.9 MiB. The workers peaked at 1,111–1,113 MiB in sessions that included host load. Median long-request CPU occupancy under contention was 0.96 logical CPUs for Low Impact, 1.70 for Balanced, 2.84 for Performance, 3.70 for the default, and 3.83 for eight spinning threads. The loaded medians use the 3–6 requests of each type that started during the host window. Some finished after it.

Balanced reduced skipped slots by 73% compared with the default in this test and added 0.89 s to median long-request latency. Performance delivered similar loaded latency to the default and reduced skipped slots by 41%. Low Impact offered the lowest measured loaded host tails and the longest latency of the three named profiles. Eight active spinning threads on four logical CPUs delayed the host most. The unloaded window showed substantial scheduling noise, and other experiments overlapped portions of this sweep. Repeat on the target application's hardware and scheduling policy.

## Footprint and sustained operation

Package sizes use the extracted inventory and actual ZIP measurements. Working-set probes sample one process around interpreter startup, NumPy and ONNX Runtime import, session creation, frontend initialization, and inference. These are process-wide measurements. The differences include touched shared pages, lazy imports, and allocator behavior. They cannot assign all bytes to individual ONNX operators or distinguish allocator reservations from live tensors.

| FP32 package | Compressed MiB | Extracted MiB | ZIP members |
|---|---:|---:|---:|
| POC 03 | 386.21 | 620.21 | 6,032 |
| POC 04 with selected upstream suites omitted | 382.13 | 602.94 | 4,417 |

In the full bundle, the ONNX graph accounts for 310.45 MiB, the 28 voice packs account for 13.95 MiB, and the private Python directory including app-local DLLs is 16.51 MiB. The largest package directories are spaCy (87.57 MiB), ONNX Runtime (37.07 MiB), SymPy (25.37 MiB), Blis (21.54 MiB), and NumPy including native libraries (41.13 MiB). The English tagger is 14.54 MiB and Misaki is 14.32 MiB. Figure groups come from the extracted bundle. Package directories and their metadata are separate entries. The ZIP inventory comparison found that all 1,615 omitted files belonged to upstream tests, and all collected licenses and corresponding-source files were present.

The FP32 process probe recorded 11.4 MiB at the interpreter checkpoint, 43.8 MiB after NumPy and ONNX Runtime imports, 379.9 MiB after session creation, and 633.1 MiB after warming both English frontends. It finished at 1,244.5 MiB after 12 requests across four voices. These voice packs stay on disk until used. The largest increases occurred during session creation, frontend initialization, and synthesis. The sustained runs exercised a different request mix and reached a higher steady working set.

The PCM microbenchmark compared ten encodes at each size using fixed-seed float32 samples. The new and old writers produced identical WAV bytes at every size. In this run the median changed from 0.266 to 0.275 ms at 48,000 frames, 3.296 to 2.164 ms at 480,000 frames, and 64.595 to 49.053 ms at 7,440,000 frames. Traced peak allocations were effectively the same. The change removes repeated full-buffer arithmetic allocations and the intermediate PCM byte copy. The result still requires a complete WAV buffer, and the worker releases its reference to that buffer after publication.

### Stability

The FP32 reference finished in 1,800.23 seconds after readiness. It completed 428 short and 72 long timed requests, and 15 additional queued requests in FIFO order. Each of five control probes confirmed queue backpressure, health during work, and cancellation of one queued and one active job. There were zero unexpected request failures. Shutdown took 0.224 s.

Its resident set rose from 632.6 MiB to 1,632.3 MiB by the 324-second checkpoint. The final set was 1,632.3 MiB and the peak was 1,643.2 MiB. The plateau is consistent with reused process and engine allocations after repeated input shapes. It does not establish how much each allocator retained or rule out slower leaks. The worker consumed 5,060 CPU seconds through the final sample.

| Reference soak case | Requests | Playable p50 / p95 / p99 (s) | Median CPU (s) |
|---|---:|---:|---:|
| Short | 428 | 0.90 / 1.54 / 1.72 | 3.49 |
| Long | 72 | 11.86 / 17.63 / 19.29 | 45.40 |

The Balanced worker completed the same 500 timed requests and 15 queued requests in 1,913.85 seconds. All five queue and cancellation probes passed. There were zero unexpected request failures. Health replies took 0.28–2.36 ms while a job was active. Active cancellation reached its terminal event 8.11–15.85 s after the initial control probe because it waited for an inference boundary. Graceful shutdown took 0.193 s. The reference run had 35 between-burst gaps longer than 100 ms. Balanced fell behind the target pace during the overlapping experiments and continued with a backlog.

| Balanced soak case | Requests | Playable p50 / p95 / p99 (s) | Median CPU (s) |
|---|---:|---:|---:|
| Short | 428 | 1.28 / 2.02 / 2.32 | 2.19 |
| Long | 72 | 16.87 / 25.10 / 26.96 | 30.04 |

Balanced started at 633.1 MiB resident and 1,380.9 MiB private committed. It reached 1,633.4 MiB resident and 2,408.2 MiB committed at the 406-second checkpoint. The final readings were 1,633.4 MiB resident and 2,408.2 MiB committed. The maximum resident set was 1,644.4 MiB. The handle count held at 535 after startup. CPU use through the final sample was 3,230 CPU seconds.

Reference first-quarter short and long medians were 0.64 and 8.64 s. The last-quarter values were 0.98 and 13.28 s. Balanced first-quarter medians were 1.57 and 22.42 s, then fell to 0.91 and 12.97 s in the last quarter. Model, corpus, and host experiments overlapped both soaks and changed the background load across those windows. The latency trend went in opposite directions and the working sets stayed flat after warm-up. These observations establish survival under changing load. A quiet matched rerun would be needed to isolate any worker-only latency trend.
