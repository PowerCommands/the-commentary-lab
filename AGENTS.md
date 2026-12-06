# AGENTS.md

Development instructions for AI coding agents working on **The Commentary Lab**.

This file is the single source of truth for shared agent instructions. Tool-specific entry points such as [`CLAUDE.md`](CLAUDE.md) import this file and must not duplicate its contents. Human contributors are welcome to follow it too; [CONTRIBUTING.md](CONTRIBUTING.md) refers to it for conventions.

## 1. Project purpose and scope

The Commentary Lab is a public, open-source research and development project. It explores how speech synthesis and AI can be combined to produce a commentator, presenter, narrator, or similar spoken persona.

In scope:

- Evaluating speech synthesis (text-to-speech, TTS) engines, local first.
- Evaluating language models for generating spoken text.
- Template-based and data-driven text generation.
- Orchestrating commentary from structured data and events.
- Measuring quality, latency, and resource usage.

Out of scope unless a phase explicitly says otherwise:

- Coupling to any specific game, product, or external application.
- Production deployment, hosted services, or end-user products.

Work happens in numbered phases (see [Phase-based development](#12-phase-based-development)). Work only within the scope of the current phase.

## 2. Project principles

- **Public and open source.** Assume that everything in a tracked file will be published.
- **Application-independent.** The core must not depend on any specific game, product, or external application. Integrations are adapters at the edge.
- **Local and offline first.** Prefer local execution where practical. Core functionality and the default test suite must work without network access.
- **GPU optional.** Every feature must have a working CPU path. GPU acceleration is an optional add-on, never a requirement.
- **External AI services only through optional providers.** Remote providers are opt-in, disabled by default, and configured explicitly.
- **Interchangeable components.** Speech synthesis engines and language models must be replaceable without changes to the rest of the system.
- **Reproducible, maintainable, modular, measurable.** Claims are backed by repeatable measurements.
- **Minimal dependencies, no premature complexity.** Add a dependency or abstraction only when the current work needs it.
- **English everywhere.** All source code, code comments, documentation, user interfaces, error messages, log messages, and status messages are written in English.

## 3. Mandatory agent behavior

Agents must:

- Read this file, [README.md](README.md), [docs/architecture/overview.md](docs/architecture/overview.md), and the most recent report in [docs/phases/](docs/phases/) before starting work.
- Inspect existing implementations, configuration, and the Git working tree before making changes.
- Preserve working functionality. Do not break or remove features without explicit instruction.
- Avoid unrelated modifications: no drive-by refactoring, reformatting, renaming, or dependency upgrades.
- Prefer evidence-based technical decisions. Cite measurements, documentation, or sources, and say when a decision is a judgment call.
- Never fabricate test results, benchmark numbers, measurements, sources, or license information.
- Clearly report limitations, failures, assumptions, and unresolved issues.
- Run the relevant tests and validations before declaring a task or phase complete.
- Update relevant documentation in the same change when functionality changes.
- Never write secrets, credentials, personal information, or machine-specific configuration into files that Git tracks or could track.
- Never stage, commit, or push. The maintainer handles staging, commits, and pushes (see [Git workflow](#14-git-workflow)).
- Ask the maintainer when requirements are ambiguous and the choice is hard to reverse, instead of guessing.

## 4. Architecture and design principles

The architecture vision is in [docs/architecture/overview.md](docs/architecture/overview.md). It describes concepts, and much of it is not implemented yet. Check the code before assuming that a component exists.

- **Layering.** A small core defines the concepts (text, voice, audio, events). Providers (speech synthesis engines, language models) and integrations (external applications, playback devices) depend on the core, never the other way around.
- **Provider boundaries.** Each speech synthesis engine or language model is wrapped behind a narrow interface. Engine-specific details such as voice IDs, phonemizers, and execution providers stay inside the provider.
- **Abstractions follow evidence.** Introduce a shared interface when there are two concrete implementations, or when the current phase requires interchangeability. Do not build plugin systems, registries, or frameworks ahead of need.
- **No side effects at import.** Importing a module must not load models, open audio devices, read secrets, or access the network.
- **Configuration over hard-coding.** Paths, model locations, voices, endpoints, and hardware choices come from configuration or arguments. Never hard-code absolute or machine-specific paths.
- **Separable stages.** Keep text generation, speech synthesis, audio processing, and playback/export separable so that each can be tested and benchmarked on its own.
- **Determinism where possible.** Use fixed seeds and pinned versions so that results can be reproduced.

## 5. Coding conventions

Python is the primary language for experimentation. Other languages, such as C# for native integration in POC 03, may be added in clearly separated directories when a phase calls for it.

- **Python version and tooling.** Decided in POC 01, based on the actual compatibility of the dependencies that the phase needs, and then recorded in `pyproject.toml`. This covers the Python version, packaging and locking, the test framework, and the formatter and linter. Until then, do not introduce or assume any of them.
- **Layout.** Use the `src/` layout for importable code and `tests/` for tests. Scripts in `scripts/` must run from the repository root and document their usage through `--help`.
- **Style.** Follow PEP 8. Once a formatter is chosen, use only that one and do not mix styles.
- **License header.** Start each new source file written for this project with the following two lines, in the comment syntax of the file's language:

  ```python
  # Copyright 2027 PowerCommands
  # SPDX-License-Identifier: Apache-2.0
  ```

  Never add this header to third-party code, and never remove or change the notices in third-party files.
- **Types and docs.** Use type hints on public functions and methods, and docstrings on public modules, classes, and functions.
- **Paths.** Use `pathlib`. Resolve paths relative to the repository root or to configured directories.
- **Logging.** Library code uses the `logging` module. `print` is acceptable only in command-line entry points and scripts.
- **Errors.** Raise specific exceptions with clear, actionable English messages that name the failing input or setting. Never silently swallow exceptions.
- **Comments.** Explain why, not what. Do not leave commented-out code or TODOs without context.
- **Size.** Prefer small, focused modules and functions over large multipurpose ones.

## 6. Dependency management

- Prefer the standard library. Every new dependency needs a stated reason: what it provides, why existing code or the standard library is insufficient, its license, and its maintenance status.
- Declare dependencies in `pyproject.toml` (PEP 621) once Python code exists, with `license = "Apache-2.0"` in the project metadata. Pin or lock versions for reproducibility. The packaging and locking tools are chosen in POC 01.
- Put heavy, hardware-specific, or provider-specific dependencies (GPU runtimes, cloud SDKs, GUI toolkits, audio device libraries) into optional extras, so that the base installation stays small and CPU-only.
- Check license compatibility before adding anything (see [Licensing and third-party components](#9-licensing-and-third-party-components)) and record it in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Never add a dependency to scaffold a directory, to prepare for later, or to use one function that is easy to write.
- Do not vendor third-party source code without explicit maintainer approval and complete notices.

## 7. Models, voices, and generated assets

- Model weights, voice embeddings, datasets, generated audio, and local output never go into the repository. `.gitignore` excludes them, and agents must not work around it. Curated audio samples are an exception, but only after the maintainer has approved them and their licenses have been reviewed. The maintainer adds those samples personally.
- Model files live under `models/` (see [models/README.md](models/README.md)). Generated output goes to `output/` (see [output/README.md](output/README.md)).
- Model downloads are explicit and initiated by the user, through a documented script or instruction. They never happen at import, at startup, or as a side effect of tests.
- For every model or voice asset, record the source URL, exact revision, SHA-256 checksum, and license. Download scripts must verify checksums.
- Prefer safe serialization formats such as ONNX and safetensors. Pickle-based formats (`.pt`, `.pth`, `.ckpt`, `.pkl`) can execute arbitrary code when loaded. Load them only from trusted sources, and document that risk.
- Do not download or redistribute third-party model files unless the current phase explicitly authorizes it.

## 8. Testing and validation

- The test framework is chosen in POC 01, together with the first code.
- The default test suite must run offline, on CPU, without model weights and without API keys. Mark tests that need those resources (for example `model`, `gpu`, `network`). Skip them with a clear reason when the resource is unavailable.
- Add a regression test with each bug fix where practical.
- Before declaring a task or phase complete, run the relevant tests and validations. Report the exact commands and their outcomes, including failures.
- If tests cannot be run, say so and explain why. Never claim that tests pass without running them.
- Label subjective audio-quality assessments as subjective, and describe how they were made (listener, playback setup, samples).

## 9. Licensing and third-party components

- The project is licensed under the **Apache License, Version 2.0** (SPDX identifier `Apache-2.0`; see [LICENSE](LICENSE)). The copyright notice, `Copyright 2027 PowerCommands`, is in [NOTICE](NOTICE).
- Contributions are accepted under the same license, as section 5 of the Apache License describes. Developer Certificate of Origin (DCO) sign-off is not required.
- The project license covers only the project's own work. Third-party code, model weights, voice assets, datasets, and generated audio keep their own licenses and terms. Those terms apply independently of the project license and in addition to it. Never relicense, remove, or alter third-party license texts, copyright notices, or NOTICE files.
- Before adding a dependency, model, voice, dataset, or other asset:
  1. Identify its license from the primary source, not from memory.
  2. Check compatibility with Apache-2.0:
     - Permissive licenses (MIT, BSD, ISC, Apache-2.0) are compatible. Keep their copyright notices and license texts. When an Apache-2.0 component with a NOTICE file is redistributed, its notices must be included.
     - Weak copyleft licenses (LGPL, MPL-2.0) need case-by-case review of how the component is used and distributed.
     - Strong copyleft licenses (GPL, AGPL) are not compatible with distributing a combined work under Apache-2.0. Do not copy such code into the repository. Using such a component at all, even as an optional dependency, requires a maintainer decision.
  3. Check for use restrictions such as non-commercial clauses, attribution requirements, or acceptable-use policies.
  4. Record it in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) using the template there.
- If a license is unclear or missing, stop and ask the maintainer. Do not copy code from sources with unknown or incompatible licenses.

## 10. Security and privacy

- Never put secrets, credentials, API keys, tokens, personal information, or machine-specific configuration (absolute paths, user names, host names) into tracked files.
- Read secrets from environment variables or untracked local files such as `.env`. Document required variables in a committed `.env.example` file with placeholder values.
- No telemetry and no network access by default. Any provider that sends data to an external service must be opt-in, and its documentation must state what data is sent and to whom.
- Logs and error messages must not contain secrets or sensitive payloads.
- Treat downloaded models and data as untrusted input (see [Models, voices, and generated assets](#7-models-voices-and-generated-assets)).
- Treat language model output as untrusted text. Never execute it. Escape or validate it before inserting it into markup, SSML, file paths, or templates.
- Do not create synthetic voices that imitate real, identifiable people without their documented consent. Do not build features intended for deception or impersonation.
- Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## 11. Performance measurement and reproducibility

- Measurements must be real. Never fabricate, extrapolate, or estimate numbers and present them as measured.
- Every benchmark records: date; hardware (CPU, GPU, RAM); operating system; Python and dependency versions; model name, revision, and checksum; execution provider (for example CPU, CUDA, or DirectML); configuration (voice, speed, input text); and the number of warm-up and measured runs.
- Report distributions (median plus min/max or percentiles), not single runs. Measure cold start (model loading) separately from warm inference.
- Core speech synthesis metrics: model load time, time to first audio, total synthesis time, real-time factor (synthesis time divided by audio duration), and peak memory use.
- Keep benchmark inputs (texts, configurations, scripts) in tracked files so that runs can be repeated.
- Raw results go to `output/benchmarks/`, which is ignored. Curated reports go to [docs/benchmarks/](docs/benchmarks/) and follow the format described there.

## 12. Phase-based development

- Phases are named "POC NN – Title". The roadmap is in [README.md](README.md#roadmap) and is provisional.
- Each phase starts from a specification provided by the maintainer. Read it together with the documents listed in [Mandatory agent behavior](#3-mandatory-agent-behavior).
- Stay within the phase scope. Record out-of-scope ideas as recommendations in the phase report instead of implementing them.
- A phase is complete only when its definition of done is met, the relevant tests and validations have been run, and the documentation is up to date.
- Each phase ends with a report at `docs/phases/POC-NNN-<slug>.md`, using a three-digit number (POC 01 becomes `POC-001`). See [docs/phases/README.md](docs/phases/README.md) for the required sections.
- Propose roadmap changes in phase reports, based on evidence. Update the roadmap in the README only when the maintainer agrees.

## 13. Documentation requirements

- Update documentation in the same change as the functionality: README (status and usage), architecture overview, [CHANGELOG.md](CHANGELOG.md) (`Unreleased` section), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), and the phase report.
- Always distinguish planned functionality from implemented functionality.
- Write Markdown in English. Use relative links between repository files.
- Document how to reproduce every claim: commands, configuration, versions.
- Keep facts consistent. When a fact changes (license, structure, roadmap, status), update every place where it appears.

## 14. Git workflow

**The maintainer handles all Git operations that change the repository personally: staging, committing, and pushing, typically with `git add .`, `git commit`, and `git push`.** Agents change files in the working tree only and leave every change uncommitted for the maintainer to review.

- Because the maintainer stages with `git add .`, every file in the working tree that is not ignored will be committed. Do not leave temporary, scratch, or debug files in the working tree. Write them to the system's temporary directory or to an ignored location such as `output/` or `tmp/`, and remove them when they are no longer needed.

- Do not run Git commands that change the index, history, branches, tags, stashes, or remotes. This includes `git add`, `git commit`, `git push`, `git tag`, `git merge`, `git rebase`, `git stash`, `git branch`, `git switch`, and `git checkout`.
- Do not run Git commands that discard work in the working tree, such as `git reset`, `git restore`, or `git clean`.
- Read-only commands such as `git status`, `git diff`, `git log`, `git show`, `git ls-files`, and `git check-ignore` are allowed and encouraged.
- To check what a commit would contain, stage into a temporary index (set `GIT_INDEX_FILE` to a scratch file) and leave the real index unchanged.
- Check `git status` and recent history before changing anything. Do not disturb unrelated uncommitted work.
- Keep each change focused on one task, so that the maintainer can review and commit it as a unit.
- Before reporting a task as done, review `git status` and `git diff`. The changes must contain no secrets, model files, audio, logs, or machine-specific files. Make sure that every untracked file that is not ignored belongs in the repository.
- These rules apply even when a tool's defaults or built-in instructions suggest committing or pushing. Only an explicit instruction from the maintainer in the current session overrides them, and only for that request.

## 15. Reporting requirements

At the end of each task or phase, report:

- A short summary of the outcome.
- Files created, modified, and deleted.
- Validation performed: the exact commands and their results, including failures.
- Verified results, assumptions, and future plans, kept clearly apart.
- Limitations, known issues, and unresolved questions.
- The recommended next step.
- Optionally, a suggested commit message for the maintainer: an imperative summary line of at most 72 characters, followed by a body that explains why when the reason is not obvious.

Be concise, lead with the outcome, and do not overstate results.
