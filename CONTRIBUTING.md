# Contributing to The Commentary Lab

Thank you for your interest in contributing. The project is at an early proof-of-concept stage, and work is organized in numbered phases (see the [roadmap](README.md#roadmap)). Contributions that fit the current phase are the easiest to accept.

## Before you start

- Read [README.md](README.md) for the project goals and current status.
- Read [AGENTS.md](AGENTS.md). It is the authoritative source for coding conventions, dependency rules, and testing, and these apply to human contributors as well as to AI coding agents. One exception is its rule that AI agents never commit: human contributors commit in their own fork or branch and open a pull request.
- For anything beyond a small fix, open an issue first to discuss the idea and how it fits the roadmap.

## Development setup

There is no code to set up yet. Instructions for the Python environment, dependencies, and tests will be added in POC 01.

## Making changes

- Keep each pull request focused on one topic.
- Write all code, comments, documentation, and messages in English.
- Follow the conventions in [AGENTS.md](AGENTS.md).
- Add or update tests for code changes. The default test suite must run offline, on CPU, and without model weights or API keys.
- Update the documentation affected by your change, including the `Unreleased` section of [CHANGELOG.md](CHANGELOG.md).
- Describe in the pull request what you changed, why, and how you validated it. Include the exact commands you ran and their results.

## What not to commit

- Model weights, voice embeddings, or datasets. Document where to obtain them instead (see [models/README.md](models/README.md)).
- Generated audio or other output (see [output/README.md](output/README.md)).
- Secrets, API keys, credentials, or `.env` files.
- Personal information or machine-specific configuration, such as absolute paths.

Curated audio samples intended for publication are an exception, but only after the maintainer has approved them and the license of the voice and model used has been reviewed and recorded in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Because audio files are ignored, such samples must be added deliberately with `git add -f`.

## Third-party components

Before you add a dependency, model, voice asset, dataset, or copied code, check that its license is compatible with the project license (Apache-2.0), and keep its original license and copyright notices intact. Code under strong copyleft licenses such as GPL or AGPL cannot be copied into the repository. Add an entry to [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). If you are unsure, ask in an issue before you add it.

## Benchmarks and measurements

Performance claims must be reproducible. Follow the requirements in [docs/benchmarks/README.md](docs/benchmarks/README.md): record the hardware, software versions, model revision, configuration, and number of runs. Never report numbers that were not measured.

## AI-assisted contributions

Contributions made with AI coding tools are welcome. The contributor is responsible for the result: review it, test it, and make sure it follows [AGENTS.md](AGENTS.md) and does not include code with unknown licensing.

## Licensing of contributions

This project is licensed under the [Apache License, Version 2.0](LICENSE). As section 5 of the license describes, any contribution that you intentionally submit for inclusion is licensed under the same terms, unless you explicitly state otherwise. By submitting a contribution, you confirm that you have the right to submit it.

Developer Certificate of Origin (DCO) sign-off is not required.

New source files start with the license header described in [AGENTS.md](AGENTS.md#5-coding-conventions).

## Reporting security issues

Do not report vulnerabilities in public issues. Follow [SECURITY.md](SECURITY.md).

## Conduct

Be respectful and constructive. Focus discussions on the work and on evidence.
