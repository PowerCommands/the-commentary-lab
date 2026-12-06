# Kokoro-82M FP32 in the Python and .NET Windows workers

## Purpose and environment

Compare CPU synthesis, process startup, distribution footprint, and interference with a synthetic host. The machine is a Core i9-12900KF with 24 logical processors and 64 GiB RAM, running Windows x64 build 26300. NVIDIA's driver lists an RTX 5090. Both workers use the CPU execution provider. The reference is the trimmed POC 04 FP32 bundle with CPython 3.10.11, ONNX Runtime 1.23.0, NumPy 2.2.6, Misaki 0.9.4, spaCy 3.8.11, and English tagger 3.8.0. The candidate uses .NET 10.0.15, SDK 10.0.201, ONNX Runtime CPU and managed 1.23.0, System.Numerics.Tensors 9.0.0, uccharan C ABI 1.2.1, and the same app-local Microsoft CRT 14.44.35211.0. The benchmark driver ran on CPython 3.10.6. The raw comparison includes the package inventories.

The shared model is `onnx/model.onnx`, Kokoro-82M v1.0 at revision `1939ad2a8e416c0acfeecc08a694d14ef25f2231`. Its SHA-256 is `8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb`. Both archives carry the same tokenizer and 28 voice packs, verified against the shared hashes. [Pinned model export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231), [asset checksums](../../scripts/kokoro-sha256.txt).

## Workloads and method

| Case | Voice and input |
|---|---|
| Cold and warm short | `af_heart` at 1.00× reading the final-bell line |
| Warm medium | `bm_george` at 1.00× reading the sports passage |
| Warm long | `am_michael` at 1.00× reading all three passages joined with one space |
| Synthetic host | POC 04 short, sports, and combined cases in a loop with one outstanding synthesis request |
| Stability | Short and long passages, alternating across all four review voices |

The texts are in the [POC 01 evaluator](../../scripts/evaluate_kokoro.py) and [POC 02 expression corpus](../../scripts/expression_cases.py). Default uses four intra-operation threads with spinning. Balanced uses two without spinning. Low Impact uses one without spinning. Performance uses four without spinning. All four use sequential execution and full graph optimization.

Each launch uses a new process and retains normal OS filesystem caching. Launch order alternates between Python and .NET within the Default and Balanced pilots. `starting` measures time from the launch request to the first worker response. `ready` includes asset hashing, model loading and English frontend preparation. The first short request starts after `ready`. Each warm round runs one of each length. Playable latency extends through JSON receipt and Base64 decoding. RTF is playable latency divided by audio duration. Working sets are Windows resident process counters. CPU is Windows kernel plus user process time during each request. Internal time to the first ONNX waveform is measured separately.

The synthetic host reuses the POC 04 integer simulation at 60 Hz with 12,000 updates per slot. The busy host and worker compete for the same four logical CPUs. Host completion lateness is relative to each 16.67 ms slot. Skipped slots indicate that the host finished too late to dispatch them. Worker throughput counts completed WAVs per observed time. The fixed workload and artificial affinity allow comparison of scheduling effects on this machine.

The stability harness paces bursts of 10 across 1,800 seconds, cycles voices, and makes every seventh request long. It tests recovery from invalid text, health while busy, queue capacity, active and queued cancellation, FIFO completion, and graceful shutdown. Other local validation and review generation ran during the soak. It measures continued operation with a changing background workload.

## Reproduction

Run from the root with the [CPU development environment and local packages](../../README.md#poc-05-python-free-windows-worker). Raw JSON stays under `output/benchmarks/poc-05/`.

```powershell
$python = '.\.venv\Scripts\python.exe'
$reference = 'output/distribution/commentary-lab-win-x64-poc04-final'
$native = 'output/distribution/poc-05-review/commentary-lab-win-x64-dotnet'
& $python -m scripts.benchmark_dotnet_runtime --python-bundle $reference --dotnet-bundle $native --launches 3 --warmups 1 --repeats 2 --host-seconds 45 --host-cpus 4 --entities 12000
& $python -m scripts.runtime_stability --bundle $native --output output/benchmarks/poc-05/stability-balanced.json --worker-arg=--cpu-profile --worker-arg=balanced
```

## New process and warm synthesis

The matched Default and Balanced rows each use three process launches, one warm-up per request length per launch, and six measured results per length. Cells report median and range.

| Worker and CPU profile | Time to starting (ms) | Time to ready (s) | ONNX load (s) | English init (s) | First short WAV (s) | Ready / peak working set (MiB) |
|---|---:|---:|---:|---:|---:|---|
| Python Default | 69 [65–73] | 3.12 [2.98–3.16] | 0.87 [0.83–0.88] | 1.91 [1.82–1.96] | 0.54 [0.47–0.55] | 633.1 [632.9–633.2] / 1572.3 [1572.0–1572.3] |
| .NET Default | 70 [66–81] | 1.19 [1.18–1.36] | 0.77 [0.76–0.90] | 0.02 [0.02–0.03] | 0.49 [0.46–0.51] | 386.6 [385.5–386.9] / 1353.7 [1352.5–1353.8] |
| Python Balanced | 67 [66–68] | 3.12 [3.11–3.12] | 0.88 [0.86–0.88] | 1.90 [1.89–1.91] | 0.76 [0.76–0.76] | 632.9 [632.6–632.9] / 1571.6 [1571.3–1571.9] |
| .NET Balanced | 68 [67–69] | 1.18 [1.18–1.19] | 0.76 [0.76–0.77] | 0.03 [0.02–0.03] | 0.76 [0.75–0.76] | 386.2 [385.4–387.0] / 1353.3 [1352.4–1353.3] |

| Worker and CPU profile | Warm short (s) | Warm medium (s) | Warm long (s) | First long waveform (s) | Long worker CPU (s) | Long RTF |
|---|---:|---:|---:|---:|---:|---:|
| Python Default | 0.55 [0.48–0.62] | 3.05 [2.50–3.19] | 10.03 [8.26–10.14] | 5.89 [4.89–6.06] | 38.20 [31.73–38.80] | 0.252 [0.207–0.255] |
| .NET Default | 0.51 [0.43–0.58] | 2.82 [2.28–3.08] | 9.64 [7.76–9.84] | 5.66 [4.55–5.88] | 38.01 [30.22–38.61] | 0.242 [0.195–0.247] |
| Python Balanced | 0.77 [0.76–0.80] | 4.14 [4.08–4.18] | 13.45 [13.28–13.69] | 7.92 [7.85–8.03] | 23.73 [23.58–24.23] | 0.338 [0.334–0.344] |
| .NET Balanced | 0.72 [0.72–0.73] | 3.95 [3.90–3.97] | 12.83 [12.76–13.28] | 7.61 [7.57–8.04] | 23.16 [23.00–24.05] | 0.322 [0.320–0.333] |

The short and medium WAVs lasted 2.400 s and 12.400 s in both workers. The two-chunk long WAV lasted 39.800 s in Python and 39.825 s in .NET. The biggest change was startup preparation. In Balanced, .NET was ready in 1.18 s versus 3.12 s for Python and used approximately 247 MiB less resident memory at readiness. Warm latency and CPU were closer. Balanced .NET used 23.16 median CPU seconds on the long request, compared with 38.01 for .NET Default, while long playable latency rose from 9.64 to 12.83 s.

| Additional .NET CPU profile | Time to ready (s) | Warm long (s) | Long worker CPU (s) | Long RTF |
|---|---:|---:|---:|---:|
| Low Impact | 1.19 | 22.34 [22.06–22.63] | 21.70 [21.31–22.09] | 0.561 [0.554–0.568] |
| Performance | 1.19 | 7.76 [7.73–7.78] | 24.48 [24.31–24.64] | 0.195 [0.194–0.195] |

These two rows are single-launch compatibility and scheduling pilots with one warm-up and two measured requests per length. They show that both presets run on the Windows CPU build. Repeated launches and host workloads would be needed to choose either profile based on these timings alone.

## Host interference

The three 45-second trials ran after the soak. Each trial scheduled 2,700 slots. The CPU mask was 15, using logical CPUs 0–3. The two loaded workers were configured for Balanced. Completion counts include the WAVs that finished within the 45-second host window.

| Host workload | Compute p50 / p95 / p99 (ms) | Completion lateness p50 / p95 / p99 (ms) | Ran / skipped / late slots | Worker WAVs within 45 s |
|---|---:|---:|---:|---:|
| Host only | 1.15 / 1.56 / 2.05 | 9.14 / 16.01 / 17.03 | 2640 / 60 / 60 | 0 |
| With Python Balanced | 1.35 / 3.52 / 7.34 | 10.43 / 19.98 / 24.88 | 2341 / 359 / 358 | 14 |
| With .NET Balanced | 1.32 / 3.80 / 7.05 | 10.63 / 20.63 / 25.46 | 2347 / 353 / 353 | 14 |

Both workers completed 18.67 WAVs per minute over their respective host windows. Each accepted a fifteenth request that finished after the window. Compared with Python, .NET skipped six fewer scheduled slots and its p95 host completion lateness was 0.65 ms higher. One window per condition limits the precision of this difference. The fixed integer workload and OS scheduling variance also limit its applicability to a game.

## Distribution footprint

| Bundle | ZIP bytes (MiB) | Extracted bytes (MiB) | ZIP files |
|---|---:|---:|---:|
| Python POC 04 trimmed FP32 | 400,693,044 (382.13) | 632,231,189 (602.94) | 4,417 |
| .NET POC 05 FP32 | 362,898,845 (346.09) | 447,236,228 (426.52) | 251 |

The candidate saved 36.04 MiB compressed (9.4%) and 176.42 MiB extracted (29.3%). The shared graph, tokenizer and voices account for 324.40 MiB extracted in each archive. The .NET ZIP used in the comparison is `output/distribution/poc-05-review/commentary-lab-win-x64-dotnet.zip`. Its SHA-256 is `2a21054ba1405b1860a95d2be6b422955e34a031f938fa10f2143e9a224b2080`.

## Sustained operation

The Balanced .NET worker completed 500 timed requests and 15 additional FIFO completions over 1,800.10 seconds after readiness, or 17.17 completed requests per minute on the paced workload. It recovered from the intentional invalid-text request. The five control probes confirmed health while busy, queue capacity, queued cancellation, active cancellation, and FIFO completion. The acknowledged active cancellations reached terminal state in 0.0004–7.932 s from the start of the corresponding control probe. The longer cases waited for an in-progress inference chunk. There were no unexpected failures. Graceful shutdown took 0.092 s.

| Case | Requests | Playable p50 / p95 / p99 (s) | Median worker CPU (s) |
|---|---:|---:|---:|
| Short | 428 | 0.892 / 1.214 / 1.384 | 1.602 |
| Long | 72 | 12.569 / 16.969 / 17.956 | 22.414 |

Resident memory moved from 386.04 MiB at readiness to 1,458.48 MiB at the final checkpoint. The sampled process lifetime peak was 1,494.26 MiB. Open handles moved from 263 to 261. Process CPU consumption between the ready and final checkpoints was 2,441.38 seconds. The long-text mix exercises allocation sizes beyond the short synthesis benchmark. A single 30-minute run cannot establish longer-term leak behavior.
