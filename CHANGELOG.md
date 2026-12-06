# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The project has no releases yet. A versioning scheme will be chosen when the first release is prepared.

## [Unreleased]

### Added

- POC 07 – Versioned internal Windows x64 archive with a CycloneDX SBOM, clean-machine PowerShell checks, application and Unity integration guidance, and repeatable memory and audio qualification.
- POC 06 – Native pronunciation dictionaries with accent-specific entries, bounded startup validation, and local ZIP qualification checks. Includes a listening comparison, clean-machine procedure, and integration and redistribution documentation.
- POC 05 – Self-contained Windows x64 .NET 10 FP32 worker, local ZIP with SHA-256 sidecar, English frontend and inference comparisons, and native runtime validation.
- POC 04 – CPU execution profiles, explicit experimental ONNX model selection, optional package test-suite trimming, host coexistence and sustained-run measurements, and identified and blind listening comparisons.

- POC 03 – Windows x64 standalone worker and ZIP build, asynchronous JSON Lines integration, a C# example, performance measurements, and a matched listening comparison.
- POC 02 – Configurable delivery and segmented pacing, an offline listening review with four voices across seven profiles, matched diagnostics, and CPU performance measurements.
- POC 01 – Local English Kokoro-82M WAV synthesis, voice and speed controls, verification of model downloads, listening-sample generation, and performance benchmarks.
- POC 00 – Project Initialization:
  - Development guidelines for AI coding agents in `AGENTS.md`, imported by `CLAUDE.md`.
  - Project documentation: `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md`, and this changelog.
  - `NOTICE` file with the copyright notice "Copyright 2027 PowerCommands".
  - Architecture vision in `docs/architecture/overview.md`.
  - Conventions for research notes, benchmark reports, and phase reports under `docs/`.
  - Repository structure: `docs/`, `src/`, `tests/`, `scripts/`, `examples/`, `models/`, `output/`.
  - `.editorconfig` and `.gitattributes` for consistent formatting and line endings.
  - Phase report: `docs/phases/POC-000-project-initialization.md`.

### Changed

- The native worker reclaims unused ONNX CPU arena regions after large chunks and writes Base64 audio in bounded segments. Its startup verifies bounded UTF-8 manifests and restricts default DLL lookup after the .NET host starts.
- The native build pins .NET SDK 10.0.404 and checks package DLLs against the pinned NuGet payloads. The C# sample drains both redirected output streams throughout the process lifetime.
- The serviced internal candidate uses signed ONNX Runtime 1.32.0 and records the exact ONNX Runtime and Eigen source locations and digests.
- The native frontend corrects common readings of Siobhan, Saoirse and street names such as St. James Street. The C# sample exercises asynchronous queueing, cancellation, and custom pronunciation.
- The C# host example can launch either extracted worker package.
- PCM conversion reuses its temporary float buffer. The worker releases completed response buffers when publication ends.

- Recorded qualitative POC 02 listening observations for the four evaluated voices.
- License changed from the GNU General Public License v3.0 to the Apache License, Version 2.0. `LICENSE` now contains the unmodified Apache-2.0 text.
- `.gitignore`: added rules for Python development, virtual environments, secrets, machine-specific configuration, model weights, generated audio, local output, temporary files, and logs. The existing Visual Studio rules are kept.
- `README.md`: replaced the initial placeholder with a full project description.

### Fixed

- The Windows native worker exits when its response pipe closes during a write, even if the host keeps stdin open.
