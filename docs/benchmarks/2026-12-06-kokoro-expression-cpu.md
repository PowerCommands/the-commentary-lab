# Kokoro-82M expression and segmented pacing on CPU

## Purpose and environment

Measure the CPU cost and time to first audio of a full-passage request, explicit segmentation, and dynamic pacing. The POC 01 medium input provides a same-text reference for the [original CPU baseline](2026-12-06-kokoro-82m.md).

Measured on 2026-12-06 on Windows x64, version 26H2 build 26300.9974, with an Intel Core i9-12900KF (24 logical processors), 63.82 GiB RAM visible to Windows, and an NVIDIA GeForce RTX 5090 (32,607 MiB reported by `nvidia-smi`). Inference ran on `CPUExecutionProvider` with four intra-op threads. The environment used CPython 3.10.6, ONNX Runtime 1.23.0, NumPy 2.2.6, Misaki 0.9.4, spaCy 3.8.11, `en_core_web_sm` 3.8.0, and num2words 0.5.14. [Pinned Windows dependencies](../../constraints-windows.txt).

The FP32 Kokoro-82M v1.0 ONNX export uses revision `1939ad2a8e416c0acfeecc08a694d14ef25f2231`. Every benchmark used `af_heart`. The assets and checksums below were verified against the repository manifest. [Pinned export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231), [checksum manifest](../../scripts/kokoro-sha256.txt).

| Asset | SHA-256 |
|---|---|
| `onnx/model.onnx` | `8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb` |
| `tokenizer.json` | `77a02c8e164413299b4b4c403b14f8e0e1c1b727db4d46a09d6327b861060a34` |
| `voices/af_heart.bin` | `d583ccff3cdca2f7fae535cb998ac07e9fcb90f09737b9a41fa2734ec44a8f0b` |

## Configuration and method

```powershell
foreach ($run in 1..3) {
    .\.venv\Scripts\python.exe -m scripts.evaluate_expression benchmark --output "output/benchmarks/kokoro-expression-cpu-$run.json"
}
```

Each invocation created a fresh session and ran the POC 01 short input as its first request, with ordinary OS file caching. Each session then ran one warm-up and five measured runs per condition, interleaving conditions. The totals below pool 15 warm observations per condition.

| Case | Input and parameters |
|---|---|
| Cold short | POC 01 short input at 1.00× |
| POC 01 medium | POC 01 sports input in one call at 1.00× |
| Dynamic single | Complete dynamic passage in one call at 1.00× |
| Dynamic segmented | Same dynamic passage, four calls at 1.00× without added pauses or fades |
| Dynamic combined | Same four segments at 0.97×, 1.04×, 1.13×, and 0.96×, with 120 ms and 500 ms after segments two and three and 5 ms fades |

The [POC 01 inputs](../../scripts/evaluate_kokoro.py) and [dynamic passage](../../scripts/expression_cases.py) are tracked. Model load includes imports of NumPy and ONNX Runtime, vocabulary parsing, and session initialization. Time to first audio ends when the first complete inference chunk is available inside the provider. The cold short request also includes loading the English tagger and voice. Synthesis includes phonemization and inference. Assembly is the remaining request time through the finished float waveform, including validation, joins, and timing overhead. WAV encoding and disk writes are outside the timed interval. Real-time factor (RTF) divides total request time by output duration, including any inserted silence. Peak working set comes from Windows after all cases and covers the whole process.

## Results

### Startup

Medians and ranges across three fresh processes. The cold short request produced 2.400 s of audio in one call and one inference chunk.

| Metric | POC 02 median [min–max] | POC 01 median [min–max] |
|---|---:|---:|
| Model initialization | 0.752 s [0.745–0.775] | 0.797 s [0.788–0.817] |
| First short synthesis | 1.505 s [1.489–1.528] | 1.573 s [1.560–1.595] |
| Peak process RAM across all cases | 974.85 MiB [974.34–975.32] | 1,395.77 MiB [1,395.59–1,396.05] |

### Warm execution

Medians and ranges across 15 runs. Audio duration and call and chunk counts were constant within each condition.

| Case | Calls / chunks | Audio (s) | First chunk (s) | Synthesis (s) | Assembly (ms) | Total (s) | RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| POC 01 medium reference | 1 / 1 | 11.450 | 2.280 [2.257–2.525] | 2.280 [2.257–2.525] | 0.111 [0.097–0.149] | 2.280 [2.257–2.525] | 0.199 [0.197–0.220] |
| Dynamic single | 1 / 1 | 9.575 | 1.894 [1.864–2.039] | 1.894 [1.864–2.039] | 0.127 [0.119–0.146] | 1.894 [1.864–2.039] | 0.198 [0.195–0.213] |
| Dynamic segmented | 4 / 4 | 10.875 | 0.680 [0.673–0.732] | 2.050 [2.028–2.170] | 0.329 [0.315–0.407] | 2.050 [2.029–2.171] | 0.189 [0.187–0.200] |
| Dynamic combined | 4 / 4 | 11.470 | 0.708 [0.696–0.738] | 2.064 [2.039–2.138] | 0.758 [0.728–0.841] | 2.065 [2.040–2.139] | 0.180 [0.178–0.186] |

## Interpretation and limitations

- On the same dynamic passage, four flat-rate calls raised median total request time by 0.156 s (8.2%) and brought the first internal waveform forward by 1.214 s. Varying the rates, adding pauses, and fading the joins raised median total time by 0.171 s (9.0%). Measured assembly costs stayed below 1 ms. The comparison combines any overhead from extra calls with the effect of synthesizing shorter text in each call.
- Segmented WAVs were longer because timing changes when text is synthesized independently and because the combined condition includes inserted silence. The longer output lowered RTF while completing the same passage took longer.
- The POC 01 medium reference in this run produced the same 11.450 s of audio. Median request time was 2.280 s compared with the earlier 2.457 s (RTF 0.199 versus 0.215). The observed ranges overlap across sessions. POC 01 also ran a 579-character input and the peak process working sets reflect different workloads.
- The measurements use one voice and one dynamic passage on one machine. Time to first internal waveform is distinct from the latency of a streaming player. The phase materializes the full passage in memory and exports a WAV.
