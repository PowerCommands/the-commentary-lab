# POC 00 – Project Initialization: Phase Report

| | |
|---|---|
| **Phase** | POC 00 – Project Initialization |
| **Date** | 2026-12-06 |
| **Status** | Approved by the maintainer, subject to adjustments that are now applied (see [section 11](#11-post-review-adjustments)). The maintainer stages, commits, and pushes the changes. |

## 1. Executive summary

The repository is now set up as a public, open-source research project with:

- Shared instructions for AI coding agents ([AGENTS.md](../../AGENTS.md), imported by [CLAUDE.md](../../CLAUDE.md)).
- Project documentation, an architecture vision, and a process for documenting third-party licenses.
- A lightweight directory structure.
- Hygiene rules for Python development, model weights, generated audio, and secrets.

The project is licensed under the **Apache License, Version 2.0**, with the notice "Copyright 2027 PowerCommands". The repository originally carried GPL-3.0. That license was preserved in the first pass, as the phase specification required, and replaced with Apache-2.0 at the maintainer's request during review. Third-party licensing obligations are documented as applying independently of the project license.

No speech synthesis, language model, graphical application, dependency, or model file was introduced.

## 2. Initial repository state

Verified at the start of the phase:

- Branch `main`, up to date with `origin/main`, with a clean working tree and a single commit (`2fa3704`, "Initial commit") by a single author.
- The `origin` remote points to the project's GitHub repository. GitHub reported the repository as **public**, with license **GPL-3.0** and **private vulnerability reporting disabled** (queried read-only with the `gh` CLI).
- Three tracked files:
  - `LICENSE`: the full text of the GNU General Public License v3.0 (674 lines), with no copyright notice.
  - `README.md`: two lines (the repository name and the project description).
  - `.gitignore`: GitHub's Visual Studio template (426 lines). Its only Python rules were `__pycache__/` and `*.pyc`. It had no rules for virtual environments, model weights, generated audio, or `.env.*` files.
- No `.gitattributes` or `.editorconfig`. Text files were stored with LF in the repository and checked out with CRLF because of the local `core.autocrlf=true` setting.
- No source code, dependencies, models, or audio.

## 3. Files created or modified

| File | Change |
|---|---|
| `LICENSE` | Replaced. The GPL-3.0 text was replaced by the unmodified Apache-2.0 text from apache.org. |
| `NOTICE` | Created. Contains the project name, "Copyright 2027 PowerCommands", and the license reference. |
| `AGENTS.md` | Created. The authoritative instructions for AI coding agents. |
| `CLAUDE.md` | Created. Contains only `@AGENTS.md`. |
| `README.md` | Rewritten. Project description, objectives, research areas, status, architecture vision, structure, roadmap, contributing, and license. The original description is kept. |
| `CHANGELOG.md` | Created. Keep a Changelog format with an `Unreleased` section. |
| `CONTRIBUTING.md` | Created. |
| `SECURITY.md` | Created. |
| `THIRD_PARTY_NOTICES.md` | Created. The documentation process, field definitions, compatibility rules, and one entry. |
| `.gitignore` | Modified. A project-specific block was appended. The Visual Studio template is unchanged. |
| `.gitattributes` | Created. |
| `.editorconfig` | Created. |
| `docs/architecture/overview.md` | Created. The architecture vision. |
| `docs/phases/README.md` | Created. Phase report conventions and index. |
| `docs/phases/POC-000-project-initialization.md` | Created. This report. |
| `docs/benchmarks/README.md` | Created. Benchmark report requirements. |
| `docs/research/README.md` | Created. Conventions for research notes. |
| `models/README.md` | Created. Rules for local model files. |
| `output/README.md` | Created. Rules for generated output. |
| `src/.gitkeep`, `tests/.gitkeep`, `scripts/.gitkeep`, `examples/.gitkeep` | Created. Empty files that make Git track the directories. |

## 4. Architectural decisions

1. **Structure follows the specification, with small additions.** `NOTICE` was added at the root. `README.md` files were added to `docs/benchmarks/`, `docs/research/`, `docs/phases/`, `models/`, and `output/`, because those directories carry rules that should sit next to the files they govern. `src/`, `tests/`, `scripts/`, and `examples/` contain only `.gitkeep`. No placeholder code was created.
2. **Python version and tooling are deferred to POC 01.** They will be chosen there based on the actual compatibility of the dependencies that the phase needs. `AGENTS.md` names no specific test framework, formatter, linter, or packaging tool. Only the `src/` layout and the use of `pyproject.toml` (PEP 621) are set as conventions. Nothing is installed or declared.
3. **Models and output are local only.** `models/` and `output/` are tracked only through their README files. Raw benchmark results go to `output/benchmarks/`, and curated reports go to `docs/benchmarks/`.
4. **Model weights and audio are ignored everywhere, by extension.** These files are ignored in every directory, not only in `models/` and `output/`, so a stray file cannot be committed by accident. Curated audio samples are added by the maintainer, after approval and license review. `*.bin`, `*.npy`, and `*.npz` are included because voice embeddings are commonly stored in those formats.
5. **LF line endings everywhere.** `.gitattributes` sets `* text=auto eol=lf`, with CRLF only for `.bat`, `.cmd`, and `.sln`. This overrides local `core.autocrlf` settings for this repository, so checksums, diffs, and scripts behave the same on every platform. `.editorconfig` matches it.
6. **The existing `.gitignore` template is kept.** User content is preserved, and the C#/.NET rules will be useful for native integration in POC 03.
7. **`AGENTS.md` is the single source of truth.** `CLAUDE.md` contains only the import directive. `CONTRIBUTING.md` refers to `AGENTS.md` instead of repeating its conventions.
8. **The architecture is conceptual, and abstractions follow evidence.** The overview describes components and open questions without prescribing implementations. Shared interfaces are to be introduced when a second implementation exists or a phase requires interchangeability. A format for decision records is proposed. None exist yet.
9. **Phase report naming.** The specification names this report `POC-000-…` while the roadmap uses "POC 00". The convention, documented in [docs/phases/README.md](README.md), is that "POC NN" maps to `POC-NNN-<slug>.md`.
10. **The maintainer owns all Git operations.** The maintainer stages (`git add .`), commits, and pushes personally. `AGENTS.md` forbids agents to change the index, history, branches, or remotes. Because `git add .` stages every file that is not ignored, `AGENTS.md` also requires agents to leave no temporary files in the working tree.

## 5. Licensing decisions

**Decision:** The project is licensed under the Apache License, Version 2.0 (`Apache-2.0`), with the copyright notice "Copyright 2027 PowerCommands". The maintainer made this decision at review. The first pass had preserved the existing GPL-3.0 license, as the phase specification required.

**Implementation:**

- `LICENSE` contains the Apache-2.0 text exactly as published at <https://www.apache.org/licenses/LICENSE-2.0.txt> (SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`). It was cross-checked against the Apache-2.0 text in GitHub's license API. The template appendix, including its `Copyright [yyyy] [name of copyright owner]` placeholder, is left unchanged, as is conventional. The actual notice is in `NOTICE`.
- The copyright notice appears in `NOTICE`, in the License section of `README.md`, and in the source-file header convention.
- Source-file header convention (`AGENTS.md`, section 5): `Copyright 2027 PowerCommands` plus `SPDX-License-Identifier: Apache-2.0`. It applies only to files written for this project, never to third-party code.
- Package metadata, once `pyproject.toml` exists, uses `license = "Apache-2.0"`.
- Contributions are licensed under Apache-2.0 according to section 5 of the license. Developer Certificate of Origin (DCO) sign-off is not required.
- Third-party obligations are kept separate. `AGENTS.md`, `CONTRIBUTING.md`, and `THIRD_PARTY_NOTICES.md` state that third-party code, models, voices, datasets, and generated audio keep their own terms, which apply in addition to the project license. They also cover compatibility (permissive is compatible; weak copyleft is case by case; strong copyleft cannot be copied in and needs a maintainer decision even as a dependency) and how NOTICE files of Apache-2.0 components are carried along.
- The only third-party entry is the Visual Studio `.gitignore` template, licensed CC0-1.0. That license was verified by fetching the upstream `LICENSE` file on 2026-12-06.

**Considerations.** These are general observations, not legal advice.

1. **History.** The initial commit (`2fa3704`) remains in the Git history with the GPL-3.0 `LICENSE`. It contained no code, only the two-line README and the `.gitignore` template, so the practical effect is negligible. All further work is under Apache-2.0.
2. **Relicensing consent.** The history had a single author when the license was changed, so no other contributor's consent was needed.
3. **Integration.** Apache-2.0 allows the project's own code to be embedded in other applications, including proprietary ones. This removes the main concern for POC 03 that GPL-3.0 raised. Third-party components can still impose restrictions on a combined distribution.
4. **Risk for POC 01.** Some speech synthesis pipelines use espeak-ng for phonemization, and espeak-ng is understood to be GPL-licensed. This has not been verified in this phase. If POC 01 needs it, `AGENTS.md` requires the license to be verified at the primary source and the use to be decided by the maintainer.
5. **GitHub license detection** reflects the pushed `LICENSE` file, so it cannot be verified before the maintainer pushes.

## 6. Validation results

All results below were obtained after the post-review adjustments. To leave the real Git index untouched, the "would be tracked" checks staged all changes into a temporary index file outside the repository. The real index has no staged changes.

| # | Check | Method | Result |
|---|---|---|---|
| 1 | Repository structure | `git ls-files` on the temporary index | 23 files, including `NOTICE` and this report. Every directory in the specification is represented. **Pass** |
| 2 | `CLAUDE.md` imports `AGENTS.md` | `cat -A CLAUDE.md` | Exactly `@AGENTS.md` followed by a newline. No duplicated content. **Pass** |
| 3 | Ignore rules | `git check-ignore --no-index` on 45 paths that must be ignored (environments, caches, IDE files, `.env*`, keys, local configuration, model files inside and outside `models/`, audio anywhere, `output/*`, temporary files, logs) and 18 that must not be (`LICENSE`, `NOTICE`, `.env.example`, README files in `models/` and `output/`, `docs/benchmarks/*`, `docs/research/*`, `examples/*.py`, `src/`, `tests/`, `pyproject.toml`) | 63 of 63 as expected. **Pass** |
| 4 | No model files or audio | Searched the would-be-tracked files for model and audio extensions | None found. **Pass** |
| 5 | No dependencies | Searched for `pyproject.toml`, `requirements*.txt`, `setup.py`/`setup.cfg`, lock files, `package.json`, and environment files | None found. No code exists. **Pass** |
| 6 | Credentials, personal information, and absolute paths | Regular-expression scan of all 23 files for drive and user-profile paths, the local user and machine name, personal names, email addresses, credential assignments, API token prefixes, and private keys | No findings. The literal `@AGENTS.md` import directive was excluded as a known false positive. The organization name "PowerCommands" appears intentionally as the copyright holder. **Pass** |
| 7 | Line endings and encoding | `git ls-files --eol`, UTF-8 decoding, BOM search | All text files use LF in the index and in the working tree, are valid UTF-8, and have no BOM. **Pass** |
| 8 | License text | SHA-256 comparison with the apache.org download, and a whitespace-normalized comparison with GitHub's Apache-2.0 license text | Byte-identical to apache.org and textually identical to GitHub's copy. **Pass** |
| 9 | License and copyright consistency | Searched all files for GPL references, copyright lines, license statements, and tool names | Every project license statement says Apache-2.0. GPL appears only as an example of an incompatible license and in the changelog's record of the change. Every copyright line reads "Copyright 2027 PowerCommands". No test, format, or packaging tool is named outside `.gitignore`. The four phase titles are identical everywhere. **Pass** |
| 10 | Internal links | A one-off script checked every relative link and heading anchor in all Markdown files | 62 links checked, 0 broken. **Pass** |
| 11 | Working tree review | `git status`, `git diff --cached` | Only the intended changes, and no stray or temporary files. Nothing staged, no commits created, nothing pushed. **Pass** |

**Automated tests:** none exist, because the project has no code yet, so none were run.

## 7. Assumptions

- Putting the copyright notice in `NOTICE`, the README, and the source-file header convention matches the maintainer's request to use it "where appropriate". The `LICENSE` appendix template was deliberately left verbatim.
- The year 2027 is used as instructed, even though this phase was carried out on 2026-12-06.
- LF line endings for all text files are acceptable to the maintainer, even though the local Git configuration uses `core.autocrlf=true`.

## 8. Known limitations

- No continuous integration is configured, because there is no code to test. The validation checks above were run locally with one-off commands and were not committed.
- GitHub settings were not changed. Private vulnerability reporting is disabled, so the fallback in `SECURITY.md` (asking for a private contact channel through a public issue) is weaker than a private report.
- Ignoring `*.bin`, `*.npy`, and `*.npz` everywhere may also exclude small legitimate test fixtures. Those would need a targeted exception or a force-add by the maintainer.
- The existing template allows `.vscode/settings.json`, `tasks.json`, `launch.json`, and `extensions.json` to be committed. These can contain machine-specific settings and need review when changed.
- The upstream commit of the Visual Studio `.gitignore` template is unknown, because GitHub inserted it at repository creation.
- The diagrams use Mermaid, which GitHub renders. Other Markdown viewers may show the source instead.
- A code of conduct is deferred, by maintainer decision.

## 9. Outstanding questions

Resolved at review:

- **License:** Apache-2.0, with "Copyright 2027 PowerCommands".
- **Code of conduct:** deferred.
- **DCO sign-off:** not required.
- **Python version and tooling:** left to POC 01, to be decided on actual dependency compatibility.
- **Commit workflow:** the maintainer stages, commits, and pushes personally.

Still open:

1. **Vulnerability reporting.** Should GitHub private vulnerability reporting be enabled for the repository?

## 10. Recommended next phase

**POC 01 – Kokoro-82M Technical Evaluation.** Suggested preparation and first steps:

1. Identify the full dependency chain (model, ONNX distribution, runtime, phonemization) and verify each license at the primary source. Check compatibility with Apache-2.0 as `AGENTS.md` describes, paying particular attention to GPL-licensed phonemizers. Record the exact revisions, SHA-256 checksums, and entries in `THIRD_PARTY_NOTICES.md` before downloading anything.
2. Choose the Python version from the versions that all required dependencies actually support. On the development machine, `python` resolves to 3.10.6, and the `py` launcher also offers 3.13.11. Then choose the packaging, test, and lint tooling, and create a minimal `pyproject.toml`, with heavy or GPU dependencies as optional extras.
3. Choose a GUI toolkit for the test application. Evaluating the standard library's Tkinter first would avoid adding a dependency.
4. Build a small benchmark harness that follows `docs/benchmarks/README.md`. Measure on CPU first, then with optional GPU execution providers.
5. Consider a minimal CI workflow (tests plus a Markdown link check) once code exists.

## 11. Post-review adjustments

The maintainer approved POC 00 subject to the following adjustments, all of which are applied:

| Adjustment | How it was applied |
|---|---|
| Replace GPL-3.0 with Apache-2.0 throughout | `LICENSE` replaced with the verified Apache-2.0 text. `AGENTS.md`, `README.md`, `CONTRIBUTING.md`, `THIRD_PARTY_NOTICES.md`, `docs/architecture/overview.md`, `CHANGELOG.md`, and this report updated. |
| Use "Copyright 2027 PowerCommands" where appropriate | `NOTICE` (new), the README License section, and the source-file header convention in `AGENTS.md`. |
| Consistent documentation and license references | Verified by validation checks 8, 9, and 10. |
| Preserve third-party licensing requirements independently | Explicit statements and compatibility rules in `AGENTS.md`, `CONTRIBUTING.md`, and `THIRD_PARTY_NOTICES.md`, plus rules for carrying NOTICE files along. |
| Defer the Code of Conduct | Recorded in sections 8 and 9. No file was created. |
| Do not require DCO sign-off | Stated in `AGENTS.md` and `CONTRIBUTING.md`. |
| Leave Python version and tooling to POC 01 | Specific tool names removed from `AGENTS.md`. The decision criterion (actual dependency compatibility) is recorded there and in section 10. |
| Re-run all relevant validation checks | Section 6. |

In addition, the maintainer's Git workflow (`git add .`, `git commit`, `git push`, all done personally) is recorded in `AGENTS.md`, section 14.
