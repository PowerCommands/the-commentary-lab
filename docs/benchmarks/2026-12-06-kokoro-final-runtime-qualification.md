# Kokoro-82M final runtime qualification

This report compares the serviced POC 07 candidate with the preserved POC 06 worker on the original CPU workload. The POC 07 comparison build keeps POC 06's ONNX version to isolate the worker changes from upstream inference differences. Both 1.23.0 hours and the 1.23.0 profile and host measurements completed. The maintainer interrupted the remaining long runs and cancelled the serviced CPU profile matrix. The four-hour endurance runs are no longer an acceptance requirement.

## Environment and inputs

The Windows x64 development machine had build 26300, an Intel Core i9-12900KF with 24 logical CPUs, 64 GiB RAM and an NVIDIA RTX 5090. All measured workers used the CPU execution provider, System.Numerics.Tensors 9.0.0, uccharan C ABI 1.2.1, and app-local CRT 14.44.35211.0. POC 06 and POC 07 `0.1.0-poc.7` used ONNX Runtime 1.23.0. The serviced POC 07 candidate `0.1.0-poc.7.1` used ONNX Runtime 1.32.0. The runtime pack was .NET 10.0.15. POC 06 used SDK 10.0.201 and POC 07 used SDK 10.0.404. The driver was Windows x64 Python 3.10.6. Package and asset versions are in the archive manifests.

The FP32 graph is Kokoro-82M v1.0 at revision `1939ad2a8e416c0acfeecc08a694d14ef25f2231`. Its SHA-256 is `8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb`. Both runtimes used the same tokenizer and 28 voice packs. Startup and warm synthesis use short `af_heart`, medium `bm_george` and long `am_michael` passages at 1.0×. The sustained controlled run rotates four voices and uses a long case every seventh request. The four-hour run also includes medium text every fifth request that wasn't long and rotates all installed voices. Both sustained runs opt into the same pronunciation dictionary. [Pinned model export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231) · [Checksums](../../scripts/kokoro-sha256.txt) · [Passages](../../scripts/evaluate_kokoro.py) · [Dictionary](../../examples/runtime-csharp/pronunciations.json)

## Method

- For each profile use three fresh workers, each with a first short inference, one all-length warmup and two measured repeats per length. Pair POC 06 and POC 07 Balanced with alternating order. Readiness includes manifest hashing, session initialization and language preparation. Playable latency runs from submission through WAV decode. Real-time factor divides playable time by waveform duration. CPU equivalents divide summed process CPU by wall time. Idle CPU is measured over one second after warm synthesis.
- Run three 45-second host trials for each candidate profile, the POC 06 Balanced control and idle. Rotate conditions. The synthetic host schedules 2,700 slots at 60 Hz with 12,000 updates per slot, sharing logical CPUs 0–3 with its synthesis worker. Report missed slots, per-window p95 completion lateness, and the number of WAVs delivered in the window. The workload and baseline measurements use the same procedure as POC 06.
- Pace ten-request bursts across each sustained interval. Every hundredth timed request exercise saturation, queued and active cancellation and FIFO recovery. Verify every WAV and finish with an idle checkpoint and graceful shutdown. Separate working set, private commit, managed diagnostics and open handles. The host workload and other qualification work share the development machine with portions of the sustained runs. Use measurements from repeated launches to judge synthesis and ready-memory regressions.

[Profile benchmark](../../scripts/benchmark_dotnet_runtime.py) · [Host workload](../../scripts/benchmark_optimization.py) · [Stability harness](../../scripts/runtime_stability.py) · [POC 06 procedure](2026-12-06-kokoro-native-runtime-qualification.md)

## Reproduce

The commands record the completed, interrupted and originally queued measurements. The `comparison-final.json` command was cancelled before launch. The first run used the unchanged POC 06 binary and the POC 06 checkout's original stability harness and pre-burst cadence. [Pinned build](../architecture/windows-distribution.md#reproduce-the-build)

```powershell
$python = '.\.venv\Scripts\python.exe'
$baseline = 'output/distribution/poc-06/commentary-lab-win-x64-dotnet'
$control = 'output/distribution/poc-07/commentary-lab-0.1.0-poc.7-win-x64-internal'
$candidate = 'output/distribution/poc-07/commentary-lab-0.1.0-poc.7.1-win-x64-internal'
$profile = @('--worker-arg=--cpu-profile', '--worker-arg=balanced')
$dictionary = @('--worker-arg=--pronunciation-dictionary', '--worker-arg=examples/runtime-csharp/pronunciations.json')
& $python -m scripts.runtime_stability --bundle $baseline --output output/benchmarks/poc-07/baseline-60m.json --seconds 3600 --requests 500 @profile @dictionary
& $python -m scripts.runtime_stability --bundle $control --output output/benchmarks/poc-07/candidate-60m.json --seconds 3600 --requests 500 --memory @profile @dictionary
& $python -m scripts.runtime_stability --bundle $control --output output/benchmarks/poc-07/candidate-4h.json --seconds 14400 --requests 2000 --memory --mixed @profile @dictionary
& $python -m scripts.runtime_stability --bundle $candidate --output output/benchmarks/poc-07/final-60m.json --seconds 3600 --requests 500 --memory @profile @dictionary
& $python -m scripts.runtime_stability --bundle $candidate --output output/benchmarks/poc-07/final-4h.json --seconds 14400 --requests 2000 --memory --mixed @profile @dictionary
& $python -m scripts.benchmark_dotnet_runtime --dotnet-bundle $candidate --baseline-dotnet-bundle $baseline --baseline-phase 6 --launches 3 --warmups 1 --repeats 2 --host-seconds 45 --host-trials 3 --host-cpus 4 --entities 12000 --output output/benchmarks/poc-07/comparison-final.json
```

For allocator comparisons use the same dictionary and Balanced options, `--mixed --memory --seconds 180 --requests 30`, plus `--worker-arg=--cpu-arena --worker-arg=enabled` or `--worker-arg=--cpu-arena --worker-arg=disabled`. Omit the arena option to measure the default selective-reclaim policy. Run the same profile command with `$control` and output `comparison.json` for the worker-only comparison. The quieter rerun for `$control` used `--host-seconds 0` and output `comparison-quiet.json`. [Memory findings and probe provenance](2026-12-06-native-runtime-memory-investigation.md)

## Results

### Same-machine POC 06 sustained reference

The preserved build completed 515 WAVs in 3,600.205 seconds after readiness. Five controls covered queue saturation, active and queued cancellation, and FIFO recovery. All ten cancellations and six rejections were expected. Peak working set was 1,504.82 MiB. From midpoint to final idle, resident memory went from 1,445.15 to 1,425.95 MiB, while private commit went from 1,454.66 to 1,506.84 MiB. This rerun reproduces the earlier peak's scale. It shows resident and private memory can move in different directions as Windows pages memory. The earlier historical POC 06 run rose 67.34 MiB in second-half resident memory.

Timed short requests had p50 / p95 / p99 playable latency of 1.093 / 1.765 / 1.928 s. The corresponding long values were 14.012 / 22.359 / 23.164 s. The rerun overlapped new builds and local synthesis workloads. Use the paired profile trials for wall-time comparison. The raw reference is `output/benchmarks/poc-07/baseline-60m.json`.

### Worker-only ONNX Runtime 1.23.0 comparison

The POC 07 comparison build and the preserved POC 06 reference shared ONNX Runtime 1.23.0. Across three Balanced launches and six measured repetitions per length, the comparison build had 1.278 s median ready time and 394.86 MiB ready working set. The paired POC 06 values were 1.242 s and 389.59 MiB. Short, medium and long medians were 0.824 / 4.995 / 16.975 s in POC 07 and 0.961 / 4.939 / 15.990 s in POC 06.

Across three host windows per condition, the POC 07 1.23.0 Balanced run skipped a median 341 slots, reached 20.60 ms median window p95 lateness, and produced 13 WAVs. POC 06 Balanced recorded 289 slots, 18.93 ms and 11 WAVs. POC 07 Low Impact recorded 154 slots, 16.90 ms and 8 WAVs. With local work overlapping portions of the trials, these are practical measurements of the tested scenarios. Raw data and ranges for all four profiles are in `output/benchmarks/poc-07/comparison.json`.

The worker-only comparison also completed 515 WAVs in 3,600.069 seconds with no unexpected failures. Its lifetime resident peak was 1,354.19 MiB, and final idle was 765.27 MiB resident and 974.09 MiB private commit. The matched POC 06 rerun peaked at 1,504.82 MiB resident and ended at 1,425.95 MiB resident and 1,506.84 MiB private commit. POC 07 still reached 1,547.34 MiB private commit at a post-warmup pre-burst sample. Budget peak private commit separately from final idle. [Allocator and managed memory analysis](2026-12-06-native-runtime-memory-investigation.md)

The worker-only rerun after the 1.23.0 one-hour jobs and listening runs finished recorded Balanced warm medians of 0.840 / 4.838 / 17.156 s, compared with paired POC 06 values of 0.787 / 4.416 / 15.926 s. The increases were 6.7%, 9.6% and 7.7%. Median ready working set was 394.5 versus 389.8 MiB. Both mixed workloads and the serviced matched-hour run overlapped this rerun. `output/benchmarks/poc-07/comparison-quiet.json` contains the repeated-trial ranges.

### Serviced 1.32.0 short and paired probes

The 180.097-second mixed probe completed 30 paced WAVs across all 28 voices and three FIFO WAVs through the queue control. Both cancellation modes and graceful shutdown passed. The paired dependency probe ran the same Balanced short, medium and long cases twice per version, alternating submission order. Playable medians for 1.32.0 were 1.099 / 5.535 / 17.790 s, versus 1.099 / 4.873 / 21.501 s for 1.23.0. Medium latency rose 13.6%. With two observations per length and concurrent local work, this is a reason to check target-host performance. It cannot supply repeated coverage of the serviced CPU profiles. Raw data are `onnx-1.32-smoke.json` and `onnx-1.32-paired-probe.json`.

### Interrupted checkpoints

The maintainer stopped all remaining qualification processes at about 22:24 local time. Windows `taskkill /T` returned access denied, and targeted PowerShell `Stop-Process` calls stopped the workers and remaining launchers. The process inventory showed no qualification descendants. Working set peaks are the Windows process lifetime values at the last recorded snapshot. Private commit maxima are maxima of the sampled Windows observations. The serviced logs contain a worker-exit error caused by the instructed stop. The stop interrupted in-flight work and prevented the timed final idle and graceful shutdown checks. Separate process lifecycle and shutdown scenarios passed.

| Raw record | Time through recorded stop or checkpoint | Timed / FIFO WAVs | Voices | Peak resident (MiB) | Max sampled private commit (MiB) |
|---|---:|---:|---:|---:|---:|
| `candidate-4h.json` | 5,215.697 s | 730 / 24 | 28 | 1,501.07 | 1,052.50 |
| `final-60m.json` | 3,098.974 s | 433 / 15 | 4 | 1,294.32 | 1,521.05 |
| `final-4h.json` | 3,098.924 s | 430 / 15 | 28 | 1,507.21 | 1,052.48 |

| Interrupted workload | Short p50 / p95 | Medium p50 / p95 | Long p50 / p95 |
|---|---:|---:|---:|
| POC 07 1.23.0 mixed | 1.057 / 1.610 s | 4.616 / 6.727 s | 14.148 / 19.029 s |
| POC 07 1.32.0 matched hour | 1.145 / 1.641 s | — | 15.855 / 21.585 s |
| POC 07 1.32.0 mixed | 1.029 / 1.604 s | 4.841 / 7.036 s | 14.073 / 19.150 s |

The 1.23.0 four-hour run had completed eight queue controls. Each 1.32.0 interrupted run completed five controls. Each completed control validated queue saturation, active and queued cancellation, and recovery. The serviced all-profile benchmark, host contention trials and fixed-affinity dependency comparison never started. Their reserved output files were absent at handoff.
