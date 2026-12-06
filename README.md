# The Commentary Lab

A proof-of-concept project that tests how speech synthesis and AI can be combined to create a commentator, presenter, narrator, or similar spoken persona.

> **Status: POC 00 – Project Initialization.** The repository structure, guidelines, and licensing are in place. No speech synthesis, language model, or application functionality has been implemented yet. Everything this README describes as *planned* is a goal, not a feature.

## Objectives

- Evaluate local, offline-capable speech synthesis engines for quality, latency, and resource use.
- Explore ways to produce text for spoken commentary: fixed templates, structured data, events, and language models.
- Develop an architecture in which speech synthesis engines and language models are interchangeable.
- Produce reproducible, measurable results and publish them openly.
- Stay application-independent, so the results can serve games, presentations, live streams, dashboards, or any other source of events, without being tied to one of them.

## Research areas

- Local neural text-to-speech, starting with Kokoro-82M on ONNX Runtime.
- Voice selection, pronunciation, speech rate, and expressiveness for commentary and presentation.
- Latency and real-time behavior on CPU, with optional GPU acceleration.
- Template-based and language-model-based generation of dynamic text.
- Commentary driven by structured data and by events.
- Multi-speaker dialogue and voice personalities.
- Audio caching, scheduling, and playback.
- Deployment and integration with external applications, including native and C# hosts.

## Principles

- **Open source and public.**
- **Application-independent:** not coupled to any specific game, product, or external application.
- **Local and offline first** where practical.
- **GPU optional:** every feature must work on CPU.
- **External AI services** only through optional providers.
- **Interchangeable** speech synthesis engines and language models.
- **Reproducible and measurable:** decisions are based on evidence.
- **Minimal dependencies** and no premature complexity.
- **English** for all code, documentation, and messages.

The full development guidelines are in [AGENTS.md](AGENTS.md).

## Current status

| Area | Status |
|---|---|
| Repository structure, development guidelines, licensing | Implemented (POC 00) |
| Local speech synthesis with Kokoro-82M and ONNX Runtime | Planned (POC 01) |
| Graphical test application for speech synthesis | Planned (POC 01) |
| Voice quality and speech characteristics evaluation | Planned (POC 02) |
| Runtime integration and distribution (native, C#) | Planned (POC 03) |
| Language models, dynamic text, commentary orchestration | Future research |

## Architecture vision

The long-term goal is a modular pipeline that turns events or data into spoken audio:

```mermaid
flowchart LR
    SRC["Data or event source"] --> ADP["Integration adapter"]
    ADP --> ORC["Commentary orchestration"]
    ORC --> TPL["Text template engine"]
    ORC --> LLM["Language model provider"]
    ORC --> TTS["Speech synthesis provider"]
    PRS["Voice and personality configuration"] --> ORC
    TTS <--> CCH["Cache"]
    TTS --> AUD["Audio processing"]
    AUD --> OUT["Playback and export"]
```

Speech synthesis engines and language models sit behind narrow provider interfaces, so they can be replaced. External applications connect through adapters, never directly to the core. This is a concept, not an implemented design. See [docs/architecture/overview.md](docs/architecture/overview.md) for the components and open questions.

## Repository structure

```text
the-commentary-lab/
├── AGENTS.md                 Instructions for AI coding agents (single source of truth)
├── CLAUDE.md                 Imports AGENTS.md for Claude Code
├── README.md                 This file
├── LICENSE                   Apache License, Version 2.0
├── NOTICE                    Copyright and attribution notice
├── CHANGELOG.md              Notable changes
├── CONTRIBUTING.md           How to contribute
├── SECURITY.md               How to report vulnerabilities
├── THIRD_PARTY_NOTICES.md    Third-party components and their licenses
├── .editorconfig             Editor formatting rules
├── .gitattributes            Line endings and binary file handling
├── .gitignore                Excluded files (environments, models, audio, secrets, output)
├── docs/
│   ├── architecture/         Architecture vision and design decisions
│   ├── research/             Research notes on engines, models, and techniques
│   ├── benchmarks/           Curated, published benchmark reports
│   └── phases/               Phase reports (one per POC phase)
├── src/                      Python source code (from POC 01)
├── tests/                    Automated tests (from POC 01)
├── scripts/                  Utility and benchmark scripts
├── examples/                 Curated examples intended for publication
├── models/                   Local model files, not committed
└── output/                   Generated audio and local results, not committed
```

`src/`, `tests/`, `scripts/`, and `examples/` are empty for now and hold only a `.gitkeep` file so that Git tracks them.

## Roadmap

The roadmap is provisional and may change based on experimental results.

### POC 00 – Project Initialization

Repository structure, documentation, licensing, and development guidelines. Report: [docs/phases/POC-000-project-initialization.md](docs/phases/POC-000-project-initialization.md).

### POC 01 – Kokoro-82M Technical Evaluation

Evaluate local speech synthesis using Kokoro-82M and ONNX Runtime through a standalone graphical test application.

### POC 02 – Voice Quality and Speech Characteristics

Evaluate voice selection, pronunciation, speech speed, expressiveness, and suitability for commentary and presentation.

### POC 03 – Runtime Integration and Distribution

Investigate deployment options, native integration, C# interoperability, and execution without a Python runtime.

### Future research

- Alternative speech synthesis engines.
- Local language models.
- Dynamic text generation.
- Structured data-driven commentary.
- Event-driven commentary.
- Multi-speaker dialogue.
- Voice personalities.
- Audio caching and scheduling.
- External application APIs.

## Getting started

There is nothing to install or run yet. Setup instructions will be added in POC 01, together with the first code.

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening an issue or pull request. Report security issues as described in [SECURITY.md](SECURITY.md), not through public issues.

## License

Copyright 2027 PowerCommands

This project is licensed under the **Apache License, Version 2.0**. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

Third-party software, model weights, voice assets, datasets, and generated audio are subject to their own licenses and terms. These apply independently of the project license and can differ from it. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
