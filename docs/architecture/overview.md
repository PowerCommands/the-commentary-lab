# Architecture Overview

**Status:** Two persistent Windows x64 workers expose the local English synthesis path over protocol v1. POC 07 hardens and measures the self-contained .NET FP32 candidate against the preserved POC 06 and Python references. The broader architecture below guides future phases.

The CLI calls one Kokoro-specific implementation. Misaki converts text to phonemes, ONNX Runtime synthesizes a waveform per chunk, and the WAV writer exports the samples at 24 kHz. The evaluation script reuses the inference session to measure repeated synthesis. [POC 01 report](../phases/POC-001-local-speech-synthesis-with-kokoro-82m.md).

The [expression module](../../src/commentary_lab/expression.py) accepts text or explicit segments, a caller-selected voice, and a named or custom rate and fade configuration. Each segment uses the same Kokoro synthesis entry point and can override the rate. The module joins speech with exact sample-count silence and short edge fades where configured. It preserves 24 kHz mono. The [POC 02 corpus](../../scripts/expression_cases.py) supplies its own wording, pronunciation annotations, and segment boundaries. The profile names describe intended delivery. Kokoro receives text, voice, and speed. [POC 02 report](../phases/POC-002-voice-expression-and-emotional-variation.md).

The [standalone worker](../../src/commentary_lab/worker.py) is a transport adapter. It verifies the local assets and holds one CPU session across requests. Its reader handles structured commands and a bounded FIFO feeds one synthesis thread. [Runtime request handling](../../src/commentary_lab/runtime.py) validates delivery settings and calls the same expression renderer and WAV encoder as the library and CLI. Hosts receive complete WAV bytes over private process pipes and can use the provider timings to distinguish first waveform from playable audio. See the [protocol](runtime-protocol.md) and [POC 03 report](../phases/POC-003-standalone-runtime-and-distribution.md).

Session configuration belongs to the Kokoro provider. The worker applies its CPU preset and explicit overrides when it creates the session. A local manifest must cover the selected graph, tokenizer, and served voices. Each experimental archive contains one graph and the shared English resources. The developer can keep a separate FP32 archive available to switch back. [Launch configuration](runtime-protocol.md#cpu-and-model-selection) and [POC 04 report](../phases/POC-004-model-optimization-and-runtime-performance.md).

The [C# worker](../../src/runtime-dotnet/) uses the official ONNX Runtime .NET API for direct CPU inference. It loads the same FP32 graph, tokenizer and voice style rows as Python. The process uses uccharan's Kokoro frontend with embedded American and British dictionaries. Inline annotations, the optional application dictionary, and built-in corrections supply validated Kokoro phonemes before native inference. Overrides and expression settings share the same token and WAV assembly rules. For isolated inference comparisons, the worker can also accept exact Kokoro phoneme chunks. A self-contained .NET 10 folder carries the native libraries and models. The host manages the pipes and process lifecycle. The worker bounds temporary Base64 output memory and asks ONNX Runtime to reclaim cache regions after large chunks. [Runtime protocol](runtime-protocol.md) · [Windows distribution](windows-distribution.md) · [Host integration](windows-host-integration.md)

## Goals

The architecture should make it possible to:

- Turn text, structured data, or events into spoken audio.
- Replace speech synthesis engines and language models without changes to the rest of the system.
- Run fully local and offline, on CPU, with GPU acceleration and external services as options.
- Measure every stage separately, so that decisions are based on data.
- Connect to any external application through adapters, without coupling the core to one of them.

## Design principles

- **Layering.** A small core defines the shared concepts. Providers and integrations depend on the core, never the reverse.
- **Narrow interfaces.** Each provider exposes the minimum surface needed. Engine-specific details stay inside the provider.
- **Abstractions follow evidence.** A shared interface is introduced when a second implementation exists or the current phase requires interchangeability. No speculative plugin frameworks.
- **Separable stages.** Text generation, speech synthesis, audio processing, and output can be used, tested, and benchmarked on their own.
- **No hidden side effects.** No model loading, device access, or network access at import time. Downloads are explicit user actions.
- **Configuration-driven.** Voices, models, paths, and hardware choices come from configuration, not from code.

## Conceptual data flow

```mermaid
flowchart LR
    SRC["Data or event source"] --> ADP["Integration adapter"]
    ADP --> ORC["Commentary orchestration"]
    ORC --> TPL["Text template engine"]
    ORC --> LLM["Language model provider"]
    PRS["Voice and personality configuration"] --> ORC
    ORC --> TTS["Speech synthesis provider"]
    TTS <--> CCH["Cache"]
    TTS --> AUD["Audio processing"]
    AUD --> OUT["Playback and export"]
    BEN["Performance benchmarking"] -.-> TTS
    BEN -.-> LLM
```

1. An external application or data source emits events or data.
2. An integration adapter translates them into the project's own event format.
3. The orchestration layer decides whether, what, and when to speak.
4. Text comes from the template engine, a language model, or both.
5. The voice and personality configuration selects the voice, speech parameters, and style.
6. A speech synthesis provider produces audio, using the cache where possible.
7. Audio processing prepares the audio, which is then played back or exported.

## Components

### Speech synthesis providers

Convert text into audio using a specific engine.

- Responsibilities: load the model, list voices, synthesize text into audio samples with a known sample rate, and report capabilities (languages, voices, streaming, phoneme or SSML input).
- Possible interface: a synthesis call that takes text, a voice, and options and returns audio plus metadata. An optional streaming variant returns audio chunks as they are produced.
- First implementation is Kokoro-82M on ONNX Runtime (POC 01). Alternative engines are a future research topic.
- Hardware: CPU by default. GPU execution providers are optional and selected through configuration.
- Open questions: the audio representation (raw float samples or encoded bytes), sentence- or chunk-level streaming, and how text normalization (numbers, names, abbreviations) is divided between the provider and the shared code.

### Language model providers

Generate or rewrite commentary text.

- Responsibilities: produce text from a prompt and context, within length and latency limits.
- Variants: local models (preferred) and remote services through optional, opt-in providers.
- Concerns: latency, reproducibility (seeds, temperature), output length control, and safe handling of untrusted output.
- Open questions: which local runtimes and model sizes are practical on CPU, and how to bound latency for real-time commentary.

### Text template engine

Produce deterministic text from templates and data.

- Responsibilities: fill templates with data values, choose among variants to avoid repetition (with a reproducible seed), and format numbers, times, and names for speech.
- Rationale: templates are fast, predictable, and offline, and they serve as the baseline that language-model output is compared against.
- Open question: whether the standard library is sufficient or a template library is justified.

### Commentary orchestration

Decide what to say and when.

- Responsibilities: receive events, prioritize them, and remove duplicates; limit the speaking rate; decide when to interrupt or drop speech; choose between template and language-model text; and keep within a latency budget.
- This is where the "commentator" behavior lives. It must stay independent of any specific application's event model.
- Open questions: the event schema, queueing and interruption policy, and whether the API is synchronous, asynchronous, or event-loop-based.

### Voice and personality configuration

Describe how a persona sounds and speaks.

- Contents: the voice per engine, speed, and other speech parameters; vocabulary and tone; template sets; and language-model instructions.
- Format: declarative configuration files. The format is to be decided.
- Engine-agnostic profiles map onto engine-specific settings, so a persona can be moved to another engine.

### Audio processing

Prepare synthesized audio for output.

- POC 02 implements concatenation, exact inserted silence, and optional short fade-outs and fade-ins at explicit joins.
- Resampling, loudness normalization, silence trimming, overlapping crossfades, and other format conversions remain candidates for future experiments.

### Audio playback and export

Deliver audio to listeners or files.

- Playback: real-time output to an audio device, through an optional dependency.
- Export: writing files (WAV first) for evaluation and publication.
- Streaming: handing audio to another process or application (see External application integration).

### Caching

Avoid synthesizing the same audio twice.

- Cache key: derived from the text, voice, engine, model revision, and synthesis parameters, so that a model update invalidates old entries.
- Uses: repeated phrases, pre-rendered template variants, and lower latency for common lines.
- Storage: local and never committed (`output/` or a user cache directory).

### Performance benchmarking

Measure each stage reproducibly.

- Metrics: model load time, time to first audio, total synthesis time, real-time factor, and peak memory, plus language-model latency when that component exists.
- Each run records its environment and configuration. Requirements are in [AGENTS.md](../../AGENTS.md#11-performance-measurement-and-reproducibility) and [docs/benchmarks/README.md](../benchmarks/README.md).

### External application integration

Let other applications use the system without coupling it to them.

- Implemented entry points include the Python API, the command-line interface, and the standalone workers' JSON Lines adapters. A [C# example](../../examples/runtime-csharp/Program.cs) launches either worker from an extracted package and reads speech asynchronously.
- Every integration is an adapter at the edge of the system.
- Licensing: the project is licensed under Apache-2.0, which allows embedding in other applications, including proprietary ones, under its conditions. Third-party components such as engines, phonemizers, runtimes, model weights, and voices carry their own terms, which can restrict how a combined distribution is licensed or used. These terms must be evaluated together with the technical options in POC 03.

## Cross-cutting concerns

- **Configuration:** one consistent mechanism for files, environment variables, and arguments.
- **Errors and logging:** specific exceptions with actionable English messages, and standard logging without secrets.
- **Threading and concurrency:** synthesis can be slow, so the orchestration model must keep the caller responsive.
- **Testing:** every component is testable offline, on CPU, and without model weights, using test doubles for providers.

## Open architectural questions

- Which audio representation and sample-rate policy to use across providers.
- Whether to stream audio and at what granularity.
- Which configuration format to use (TOML would be available from the standard library on Python 3.11 and later).
- How providers are discovered: explicit registration or package entry points. Decide when there are two or more providers.
- Which pronunciation, timing, and prosody differences in the native frontend require correction before adoption.

## Decision records

Significant architectural decisions should be recorded as short documents in this directory, named `NNNN-short-title.md`. Each describes the context, the decision, the alternatives considered, and the consequences. None have been made yet.
