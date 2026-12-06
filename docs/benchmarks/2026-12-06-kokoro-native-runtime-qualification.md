# Kokoro-82M native runtime qualification

The measurements compare the candidate's four CPU profiles and quantify host contention and memory retention. The POC 05 Balanced worker is the comparison release.

## Environment and inputs

Windows x64 development machine, Intel Core i9-12900KF with 24 logical CPUs, 64 GiB of RAM, Windows build 26300, and an RTX 5090 listed by the installed NVIDIA driver. Both measured workers use the CPU execution provider. The runtime dependencies are .NET 10.0.15, ONNX Runtime native and managed 1.23.0, System.Numerics.Tensors 9.0.0, uccharan C ABI 1.2.1, and Microsoft CRT 14.44.35211.0. The archive is built with SDK 10.0.201 and the driver runs on Python 3.10.6. Each archive contains the full dependency and file inventories.

The FP32 graph is Kokoro-82M v1.0 at revision `1939ad2a8e416c0acfeecc08a694d14ef25f2231`. Its SHA-256 is `8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb`. Both workers use the same graph, 28 voice packs, and tokenizer. [Publisher export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231), [asset checksums](../../scripts/kokoro-sha256.txt).

## Procedure

- Startup and synthesis use the POC 05 benchmark procedures and inputs. Each profile gets three new processes. After the first short request, each process runs one warm-up and two measured requests per text length. The short passage uses `af_heart`, the medium sports passage uses `bm_george`, and the long three-passage input uses `am_michael`, all at 1.0×. The first launch and the later launches use normal Windows filesystem caching. `starting` measures time to the first response, and `ready` includes asset hashing, model load, and language initialization. Playable latency runs from request submission through WAV decoding. RTF is playable latency divided by output duration. CPU equivalents are process user plus kernel seconds divided by wall time. Every process also completes one queue and cancellation control after the warm synthesis measurements.
- Host interference uses the POC 05 affinity-limited 60 Hz simulation. Each condition has three 45-second trials of 2,700 scheduled slots with 12,000 updates per slot. The worker alternates short, long, and combined jobs. The host and worker share logical CPUs 0–3. Conditions rotate between trials. Throughput counts WAVs that finished within the host's measured interval.
- The Balanced stability run uses a persistent process for at least 3,600 seconds after readiness. Bursts of ten requests cycle across the four review voices. Every seventh request uses the long text. Five controls check saturation, queue health and FIFO order, and measure cancellation from the host's send timestamp to acknowledgment and terminal response. The example dictionary is enabled. Earlier corpus and local validation jobs overlap the early part of the run. The profile and host benchmark begins after the sustained worker has exited.

The [benchmark source](../../scripts/benchmark_dotnet_runtime.py), [text inputs](../../scripts/evaluate_kokoro.py), [host workload](../../scripts/benchmark_optimization.py), and [stability harness](../../scripts/runtime_stability.py) define the measurement and sampling procedures.

## Reproduce

Use the [candidate build procedure](../architecture/windows-distribution.md#reproduce-the-build) and preserve the original POC 05 bundle. From the repository root:

```powershell
$python = '.\.venv\Scripts\python.exe'
$candidate = 'output/distribution/poc-06/commentary-lab-win-x64-dotnet'
$baseline = 'output/distribution/poc-05-review/commentary-lab-win-x64-dotnet'
& $python -m scripts.runtime_stability --bundle $candidate --output output/benchmarks/poc-06/stability-balanced.json --seconds 3600 --requests 500 --worker-arg=--cpu-profile --worker-arg=balanced --worker-arg=--pronunciation-dictionary --worker-arg=examples/runtime-csharp/pronunciations.json
& $python -m scripts.benchmark_dotnet_runtime --dotnet-bundle $candidate --baseline-dotnet-bundle $baseline --launches 3 --warmups 1 --repeats 2 --host-seconds 45 --host-trials 3 --host-cpus 4 --entities 12000 --output output/benchmarks/poc-06/comparison.json
```

The raw stability and profile JSON records are under `output/benchmarks/poc-06/`. See the [POC 05 benchmark](2026-12-06-kokoro-dotnet-runtime.md) for the historical baseline.

## Results

### Startup and synthesis

The cells show median [minimum–maximum], except first / later readiness, which shows the first observed launch and median of the two later launches. The disk cache was left in its normal state. Each first synthesis ran in a new process after readiness.

| Worker and profile | Starting (ms) | Ready (s) | First / later ready (s) | Model load (s) | First short (s) | Ready working set (MiB) | Peak working set (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|
| POC 06 Default | 65 [62–70] | 1.15 [1.14–1.16] | 1.16 / 1.14 | 0.73 [0.72–0.74] | 0.46 [0.46–0.47] | 389.4 [388.8–390.2] | 1,365.6 [1,363.7–1,366.2] |
| POC 06 Balanced | 63 [62–65] | 1.15 [1.15–1.15] | 1.15 / 1.15 | 0.72 [0.72–0.73] | 0.73 [0.73–0.75] | 389.6 [387.8–389.9] | 1,364.8 [1,363.4–1,365.0] |
| POC 06 Low Impact | 64 [61–65] | 1.15 [1.13–1.16] | 1.16 / 1.14 | 0.73 [0.71–0.73] | 1.27 [1.27–1.28] | 389.5 [389.2–389.6] | 1,365.1 [1,364.8–1,365.2] |
| POC 06 Performance | 64 [62–66] | 1.15 [1.15–1.16] | 1.16 / 1.15 | 0.73 [0.73–0.74] | 0.47 [0.46–0.48] | 389.3 [388.5–389.7] | 1,364.9 [1,364.1–1,365.7] |
| POC 05 Balanced rerun | 63 [61–68] | 1.13 [1.11–1.15] | 1.13 / 1.13 | 0.72 [0.71–0.74] | 0.75 [0.74–0.76] | 387.0 [385.4–387.4] | 1,353.9 [1,352.3–1,354.0] |

| Worker and profile | Short (s) | Medium (s) | Long (s) | Long RTF | Long CPU equivalents | Idle CPU equivalents |
|---|---:|---:|---:|---:|---:|---:|
| POC 06 Default | 0.42 [0.42–0.43] | 2.27 [2.26–2.29] | 7.45 [7.41–7.51] | 0.187 [0.186–0.189] | 3.96 [3.95–3.98] | 1.006 [0.989–1.019] |
| POC 06 Balanced | 0.69 [0.68–0.69] | 3.72 [3.69–3.73] | 12.14 [12.11–12.18] | 0.305 [0.304–0.306] | 1.81 [1.79–1.82] | 0.000 |
| POC 06 Low Impact | 1.22 [1.21–1.23] | 6.61 [6.60–6.66] | 21.46 [21.36–21.50] | 0.539 [0.536–0.540] | 0.98 [0.97–0.99] | 0.000 |
| POC 06 Performance | 0.43 [0.43–0.43] | 2.27 [2.27–2.29] | 7.45 [7.41–7.49] | 0.187 [0.186–0.188] | 3.13 [3.09–3.21] | 0.000 |
| POC 05 Balanced rerun | 0.69 [0.68–0.69] | 3.73 [3.70–3.75] | 12.14 [12.09–12.17] | 0.305 [0.304–0.306] | 1.81 [1.80–1.83] | 0.000 |

The historical POC 05 Balanced result was 1.18 s to ready, 386.2 MiB ready, and 0.72 / 3.95 / 12.83 s for short / medium / long text. In the paired rerun the candidate was 0.020 s later to ready, used 2.6 MiB more resident memory at readiness, and had 10.9 MiB more peak resident memory. Warm synthesis was within 0.01 s for every median. The English initialization median rose from about 0.03 to 0.04 s with the new frontend setup. This is a comparable performance result. The brief idle windows measured about one logical CPU for the spin-enabled Default profile and zero to the process counter's resolution for the three non-spinning profiles.

Median time from a long request's synthesis start to its first ONNX waveform was 4.42 s for Default and Performance, 7.21 s for Balanced, and 12.72 s for Low Impact. The entire WAV is playable after all chunks complete and transfer.

### Queue and shutdown

Every profile passed the three queue controls. Each control filled the four waiting slots, received `queue_full` for the surplus request, cancelled one queued and one active job, and completed the remaining jobs in FIFO order.

| Profile | Queued cancellation terminal (ms) | Active cancellation terminal (s) | Graceful shutdown (s) |
|---|---:|---:|---:|
| Default | 0.898 [0.876–1.011] | 4.416 [4.401–4.493] | 0.065 [0.065–0.065] |
| Balanced | 0.983 [0.876–1.021] | 7.188 [7.182–7.206] | 0.065 [0.063–0.066] |
| Low Impact | 0.955 [0.865–0.988] | 12.693 [12.685–12.707] | 0.063 [0.063–0.064] |
| Performance | 0.840 [0.759–0.925] | 4.407 [4.389–4.423] | 0.065 [0.064–0.065] |

The timed controls cancelled the active job just after it entered native inference. Terminal timing reflects the expected wait for the in-flight chunk.

### Host interference

The cells show median [minimum–maximum] across three 45-second windows per condition. For lateness, each window contributes its own p95. All trials used affinity mask 15.

| Host condition | Skipped of 2,700 slots | p95 completion lateness (ms) | WAVs completed in window |
|---|---:|---:|---:|
| Host only | 56 [55–65] | 16.04 [16.02–16.09] | 0 |
| POC 06 Default | 922 [910–950] | 31.17 [30.73–32.30] | 16 [16–16] |
| POC 06 Balanced | 432 [424–441] | 22.46 [21.93–22.80] | 15 [15–15] |
| POC 06 Low Impact | 268 [107–557] | 22.41 [16.40–31.61] | 9 [8–9] |
| POC 06 Performance | 595 [589–598] | 25.25 [25.17–25.52] | 16 [16–16] |
| POC 05 Balanced rerun | 394 [391–443] | 22.66 [21.89–22.91] | 15 [14–15] |

The Balanced candidate skipped 38 more slots at the median than the POC 05 rerun, or 1.4 percentage points of the scheduled slots. Their observed ranges overlapped. Host p95 was 0.20 ms lower and median WAV throughput was equal. The historical POC 05 result was 353 skipped slots in one window. The same-machine POC 05 rerun also exceeded that historical count, so the data do not isolate the effect of the frontend change on host skips. Three repeats and the synthetic workload limit inference about real applications.

Use **Balanced** as the general-purpose host starting point. Its 15 WAVs per window were close to the fastest profiles and its frame measurements had a tight three-trial range. Low Impact had the fewest median skips and used one CPU thread. It produced eight to nine WAVs per window and had a wider range of host outcomes. Use it when tighter worker CPU use is more important than synthesis throughput, then check the target host's frame budget. Performance is appropriate when four worker threads can be reserved or while generating audio offline. Default retains the original spin-enabled behavior and showed the most interference in this setup.

### Sustained operation

The Balanced worker completed the run in 3,600.083 seconds after readiness. Of 531 synthesis submissions, 515 completed, ten cancelled as expected, five were rejected with `queue_full`, and one produced the intentional `invalid_text`. There were zero unexpected failures. Five queue controls covered active and queued cancellation and delivered 15 of the successful WAVs in FIFO order. Graceful shutdown took 0.077 s.

| Timed workload | Requests | Playable latency p50 / p95 / p99 (s) | Median worker CPU per job (s) |
|---|---:|---|---:|
| Short | 428 | 0.816 / 0.957 / 0.997 | 1.469 |
| Long | 72 | 11.480 / 12.237 / 12.509 | 20.633 |

Queued cancellation reached its terminal event in 0.074–0.678 ms, with a 0.105 ms median. The active cancellation acknowledgment took 0.069–0.758 ms. Active terminal events took 0.00015–7.296 s. Four of the five completed within a millisecond and one waited for the native chunk. Host timeouts should allow for the observed long case and hardware variability.

Working set was 389.90 MiB at readiness, 1,341.45 MiB after the first ten timed requests, 1,434.68 MiB at the midpoint, and 1,502.02 MiB at shutdown. The process lifetime peak recorded at the final checkpoint was 1,519.04 MiB. Growth was 1,112.12 MiB from readiness and 67.34 MiB from the midpoint to the last snapshot. Open handles were 255 at both endpoints. User plus kernel CPU increased by 2,141.58 s, averaging 0.595 logical CPU equivalents across the full paced hour. The late working set growth and observed peak are both relevant to a host budget. The run did not attribute retained allocations or establish a longer-term upper bound.

The POC 05 30-minute run used the same count of timed requests with shorter intervals and reached a 1,494.26 MiB peak. Pacing and background load differ. The POC 06 results demonstrate the longer operating interval and comparable memory scale.
