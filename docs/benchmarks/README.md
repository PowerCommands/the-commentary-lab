# Benchmark Reports

This directory contains curated benchmark reports that are intended for publication. Raw results go to `output/benchmarks/`, which Git ignores. A report here summarizes them.

- [Kokoro-82M CPU baseline and RTX 5090 compatibility](2026-12-06-kokoro-82m.md)
- [Kokoro-82M expression and segmented pacing on CPU](2026-12-06-kokoro-expression-cpu.md)
- [Kokoro-82M standalone Windows x64 worker](2026-12-06-standalone-runtime-cpu.md)
- [Kokoro-82M model and CPU optimization on Windows](2026-12-06-kokoro-runtime-optimization.md)
- [Kokoro-82M FP32 in the Python and .NET Windows workers](2026-12-06-kokoro-dotnet-runtime.md)
- [Kokoro-82M native runtime qualification](2026-12-06-kokoro-native-runtime-qualification.md)
- [Kokoro-82M final runtime qualification](2026-12-06-kokoro-final-runtime-qualification.md)
- [Native runtime memory investigation](2026-12-06-native-runtime-memory-investigation.md)

## Naming

`YYYY-MM-DD-<topic>.md`, for example `2027-01-15-kokoro-82m-cpu-latency.md`.

## Required contents

Every report must include:

1. **Purpose:** the question that the benchmark answers.
2. **Environment:** CPU, GPU, RAM, operating system, Python version, versions of the relevant dependencies, and the execution provider (for example CPU, CUDA, or DirectML).
3. **Model:** name, source URL, revision, and SHA-256 checksum of the files used.
4. **Configuration:** voice, speed, and other parameters; the input texts, or a link to the committed input files.
5. **Method:** the script and command used, the number of warm-up runs and measured runs, and how timing was taken.
6. **Results:** median plus min/max or percentiles. Cold start (model loading) is reported separately from warm inference.
7. **Interpretation and limitations:** what the results do and do not show.

## Core metrics for speech synthesis

| Metric | Definition |
|---|---|
| Model load time | Time from start to a model that is ready for inference. |
| Time to first audio | Time from submitting text to the first audio sample being available. |
| Total synthesis time | Time to synthesize the complete input. |
| Real-time factor (RTF) | Total synthesis time divided by the duration of the produced audio. Values below 1.0 are faster than real time. |
| Peak memory | Maximum resident memory during the run. |

## Rules

- Report only measured values. Label estimates as estimates, and keep them out of results tables.
- Commit the inputs and scripts needed to repeat the benchmark.
- Do not commit generated audio. If a published listening sample is needed, follow [CONTRIBUTING.md](../../CONTRIBUTING.md#what-not-to-commit).
