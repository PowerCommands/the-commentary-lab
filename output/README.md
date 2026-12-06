# Output

This directory holds generated files, such as synthesized audio, local benchmark results, and logs. **Its contents are never committed.** Git ignores everything here except this file.

## Suggested layout

```text
output/
├── audio/        Synthesized audio
├── benchmarks/   Raw benchmark results
├── distribution/ Standalone Windows x64 ZIP and extracted build
└── logs/         Run logs
```

## Publishing results

- Summarize benchmark results in a curated report in [docs/benchmarks/](../docs/benchmarks/).
- Audio samples may be published only after review, as described in [CONTRIBUTING.md](../CONTRIBUTING.md#what-not-to-commit).

For POC 02, open `audio/poc-02/index.html` in a browser after generating the [listening package](../README.md#poc-02-listening-review). The folder also contains the listening guide and the WAV files referenced by the page.

For POC 03, open `audio/poc-03/index.html` to compare each reference take with the corresponding standalone take. The [build procedure](../README.md#poc-03-standalone-worker) creates the ZIP and extracts its contents under `distribution/`. Keep its build inputs, archives, audio, and raw measurements local.

For POC 04, open `audio/poc-04/index.html` or `audio/poc-04/blind.html` after generating the matched audio. The guide records checks, levels, duration differences, and excluded exports. Benchmark and stability JSON goes in `benchmarks/poc-04/`. [Reproduction commands](../README.md#poc-04-runtime-optimization).

For POC 05, open `audio/poc-05/blind.html` for randomized A/B tracks or `audio/poc-05/index.html` for labels, phoneme differences and the matching-input inference track. `audio/poc-05/comparisons.json` holds the measured durations, levels, pauses, PCM differences and audio hashes. Benchmark, stability and isolation JSON goes in `benchmarks/poc-05/`. [Reproduction commands](../README.md#poc-05-python-free-windows-worker).

For POC 06, compare the POC 05 and candidate worker in `audio/poc-06/blind.html`. The identified page `audio/poc-06/index.html` includes the Python reference, direct phoneme replay, and example dictionary takes. Raw performance, stability, and local isolation results go in `benchmarks/poc-06/`. The local ZIP, SHA-256 sidecar, and extracted inventory are in `distribution/poc-06/`. The independent build is in `distribution/reproduction/poc-06/`. [Reproduction commands](../README.md#poc-06-native-runtime-qualification).

For POC 07, see `audio/poc-07-onnx-1.32/index.html`, `blind.html` and `comparisons.json` for the serviced candidate's listening corpus. The earlier `audio/poc-07/` corpus uses the comparison build with ONNX Runtime 1.23.0. Raw allocator probes, sustained runs, CPU profiles and isolation results are in `benchmarks/poc-07/`. The versioned internal ZIPs, sidecars and extracted SBOMs are in `distribution/poc-07/`. The independent builds are in `distribution/reproduction/poc-07/`. [Build and validation commands](../docs/architecture/windows-distribution.md)

The two completed 1.23.0 matched-hour records are `baseline-60m.json` and `candidate-60m.json`. The preserved checkpoint files `candidate-4h.json`, `final-60m.json` and `final-4h.json` represent interrupted runs. Exit errors at the final serviced checkpoints came from the instructed process stop. [Checkpoint interpretation](../docs/benchmarks/2026-12-06-kokoro-final-runtime-qualification.md#interrupted-checkpoints)
