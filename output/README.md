# Output

This directory holds generated files, such as synthesized audio, local benchmark results, and logs. **Its contents are never committed.** Git ignores everything here except this file.

## Suggested layout

```text
output/
├── audio/        Synthesized audio
├── benchmarks/   Raw benchmark results
└── logs/         Run logs
```

## Publishing results

- Summarize benchmark results in a curated report in [docs/benchmarks/](../docs/benchmarks/).
- Audio samples may be published only after review, as described in [CONTRIBUTING.md](../CONTRIBUTING.md#what-not-to-commit).
