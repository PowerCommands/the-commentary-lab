# Kokoro-82M standalone Windows x64 worker

## Purpose and environment

Measure startup, host-visible latency, memory, process CPU use and distribution size for the standalone POC 03 worker. Compare the same FP32 model, voice and passages with the POC 02 in-process CPU baseline. [POC 02 benchmark](2026-12-06-kokoro-expression-cpu.md).

Measured on 2026-12-06 on Windows x64 26H2 build 26300.9974, with an Intel Core i9-12900KF (24 logical processors), 63.82 GiB RAM visible to Windows, and an NVIDIA GeForce RTX 5090 (32,607 MiB reported by `nvidia-smi`). The worker used CPython 3.10.11, ONNX Runtime 1.23.0, NumPy 2.2.6, Misaki 0.9.4, spaCy 3.8.11, English tagger 3.8.0, and num2words 0.5.14. Inference used the CPU execution provider with four intra-op threads. Each raw report lists the full package inventory. [Windows package versions](../../constraints-windows.txt).

## Assets and configuration

The worker verified the Kokoro-82M v1.0 FP32 assets at each launch. All timings used `af_heart`. [Pinned ONNX export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231), [full checksum manifest](../../scripts/kokoro-sha256.txt).

| Asset at revision `1939ad2a8e416c0acfeecc08a694d14ef25f2231` | SHA-256 |
|---|---|
| FP32 `onnx/model.onnx` | `8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb` |
| `tokenizer.json` | `77a02c8e164413299b4b4c403b14f8e0e1c1b727db4d46a09d6327b861060a34` |
| `voices/af_heart.bin` | `d583ccff3cdca2f7fae535cb998ac07e9fcb90f09737b9a41fa2734ec44a8f0b` |

| Case | Input |
|---|---|
| Cold short | POC 01 short passage at 1.00× |
| POC 01 medium | POC 01 sports passage at 1.00× |
| Dynamic single | POC 02 dynamic passage in one call at 1.00× |
| Dynamic segmented | Same passage in four calls at 1.00× |
| Dynamic combined | Four calls at 0.97×, 1.04×, 1.13× and 0.96×, with 120 and 500 ms of inserted silence and 5 ms fades |

The tracked inputs are in the [POC 01 evaluator](../../scripts/evaluate_kokoro.py) and the [expression corpus](../../scripts/expression_cases.py).

## Method

After building the [standalone ZIP and extracted directory](../../README.md#poc-03-standalone-worker), run:

```powershell
foreach ($run in 1..3) {
    .\.venv\Scripts\python.exe -m scripts.benchmark_runtime --bundle output/distribution/commentary-lab-win-x64-poc03 --output "output/benchmarks/poc-03-final-$run.json"
}
```

Each invocation launched a fresh worker with ordinary Windows filesystem caching, made one cold short request, then interleaved one warm-up and five measured runs for each of four warm conditions. That gives three launches, 15 warm observations per condition, and 25 requests per process including warm-ups. Results below report medians and min–max. No concurrent requests were queued during timed runs.

Cold start ends at receipt of `starting`. Readiness ends at receipt of `ready` and includes hashing, ONNX model initialization and preparing the American and British frontends. The first waveform is the first internal ONNX chunk. Render time includes phonemization, inference and float assembly. Complete response includes queued execution, PCM encoding, Base64 encoding and pipe transfer. Playable time includes host JSON parsing and Base64 decoding. RTF in the table uses host playable time divided by the audio duration. Memory values are Windows process working sets. CPU time is the sum of user and kernel CPU seconds divided by elapsed request time across the warm-up and measured requests.

## Results

| Startup and shutdown | Median seconds | Min–max seconds |
|---|---:|---:|
| Fresh process to `starting` | 0.069 | 0.065–0.069 |
| Model asset verification | 0.282 | 0.278–0.305 |
| Model initialization including ONNX Runtime import | 0.872 | 0.862–0.876 |
| English frontend preparation | 1.835 | 1.825–1.888 |
| Fresh process to `ready` | 3.071 | 3.040–3.115 |
| Shutdown to process exit | 0.152 | 0.139–0.159 |

Each timing cell below shows the median and its min–max range.

| Case | First waveform, s | Render, s | Response, s | Playable, s | Audio, s | Host RTF |
|---|---:|---:|---:|---:|---:|---:|
| Cold short | 0.497 (0.489–0.507) | 0.497 (0.489–0.507) | 0.498 (0.490–0.508) | 0.499 (0.491–0.509) | 2.400 | 0.208 (0.204–0.212) |
| POC 01 medium | 2.480 (2.328–2.867) | 2.480 (2.328–2.867) | 2.484 (2.332–2.873) | 2.487 (2.335–2.876) | 11.450 | 0.217 (0.204–0.251) |
| Dynamic single | 2.042 (1.975–2.556) | 2.042 (1.975–2.556) | 2.045 (1.979–2.560) | 2.047 (1.982–2.561) | 9.575 | 0.214 (0.207–0.268) |
| Dynamic segmented | 0.743 (0.704–1.122) | 2.238 (2.113–2.936) | 2.241 (2.117–2.939) | 2.243 (2.119–2.942) | 10.875 | 0.206 (0.195–0.270) |
| Dynamic combined | 0.759 (0.721–0.937) | 2.273 (2.114–2.487) | 2.277 (2.118–2.492) | 2.280 (2.120–2.495) | 11.470 | 0.199 (0.185–0.217) |

| Working set | Median MiB | Min–max MiB |
|---|---:|---:|
| At readiness | 632.81 | 632.54–633.24 |
| After the first request | 676.73 | 676.48–677.15 |
| After 25 requests | 1,072.41 | 1,072.03–1,073.19 |
| Process peak | 1,075.63 | 1,075.19–1,076.34 |

The working-set spread across each process's final five combined-case observations was at most 1.31 MiB. The process used the equivalent of 3.94 logical CPUs (3.93–3.95) averaged over warm request time, about 16.4% of the host's 24 logical CPUs. These runs cover a small set of recurring input shapes.

The measured final distribution occupied 650,337,085 bytes (620.21 MiB) extracted and 404,966,685 bytes (386.21 MiB) zipped. Kokoro assets accounted for 340,158,449 bytes (324.40 MiB), including 14,622,720 bytes (13.95 MiB) of voice packs. The private interpreter and native support DLLs occupied 17,308,969 bytes (16.51 MiB). The installed packages, including the English tagger, occupied 291,535,779 bytes (278.03 MiB).

## Comparison and limitations

POC 02's median in-process model initialization was 0.752 s. Its warm medium, dynamic single and dynamic combined render medians were 2.280 s, 1.894 s and 2.065 s. POC 03's corresponding medians were 2.480 s, 2.042 s and 2.273 s. This comparison combines different CPython patch releases, initialization paths, package layouts, and run schedules. PCM preparation and pipe delivery contributed several milliseconds in these requests. No paired test isolated the cause of the broader render timing difference. [POC 02 methods and measurements](2026-12-06-kokoro-expression-cpu.md).

POC 02's median peak working set was 974.85 MiB versus 1,075.63 MiB here. This worker loads both accent frontends before readiness. POC 02's benchmark used only the American frontend. The comparison also includes the worker and WAV response buffers. Longer or more varied requests can add memory beyond this test's plateau.

For the combined case, a first waveform was available internally at 0.759 s and complete bytes were playable by the host at 2.280 s. Streaming an early segment could shorten host playback latency. It would require explicit framing, backpressure, a strategy for fades at chunk boundaries, and a response for partial audio on error or cancellation.

The pinned publisher lists a 326 MB FP32 graph, a 163 MB FP16 graph, and quantized graph variants at 92.4 MB and 86 MB. This establishes potential package savings from the graph alone. CPU operator support, latency, peak memory, and perceived speech quality for those exports remain unmeasured. ONNX Runtime's quantization guidance recommends checking accuracy and operator support for the target hardware. Thread count and allocator settings are candidates for a controlled CPU sweep. [Pinned model artifacts](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231/onnx), [quantization guidance](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [CPU thread guidance](https://onnxruntime.ai/docs/performance/tune-performance/threading.html).
