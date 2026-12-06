# Third-Party Notices

This file records third-party components used by or distributed with The Commentary Lab, together with their licenses and obligations.

The project itself is licensed under the [Apache License, Version 2.0](LICENSE) (copyright notice in [NOTICE](NOTICE)). That license covers only the project's own work. Third-party software, model weights, voice assets, datasets, and generated audio are separate works under their own licenses and terms. Those terms apply independently of the project license and in addition to it, and they are recorded here. The project never relicenses third-party material.

## Current components

### Distributed in this repository

| Component | Version | Source | License | Copyright | Redistribution requirements | Restrictions |
|---|---|---|---|---|---|---|
| GitHub `.gitignore` template (Visual Studio) | Snapshot taken when the repository was created; upstream commit not recorded | <https://github.com/github/gitignore> | CC0-1.0 | GitHub, Inc. and contributors (public domain dedication) | None | None |

The Visual Studio template forms the first part of [.gitignore](.gitignore). The project-specific rules after it were written for this project.

### Runtime dependencies

None. The project has no code and no dependencies yet.

### Models, voices, and datasets

None. No model weights, voice assets, or datasets are distributed or referenced yet.

## When to add an entry

Add an entry before any of the following is merged:

- A runtime or development dependency, declared in `pyproject.toml` or elsewhere.
- Third-party source code that is copied or adapted into the repository.
- A model, voice asset, or dataset that the project downloads, references, or documents for use, even if it is not redistributed.
- Fonts, icons, images, or other media.
- Published audio samples generated with a third-party model or voice.

## Required information

For each component, record:

| Field | Description |
|---|---|
| Component | The name of the project, package, model, or asset. |
| Version | The exact version, release tag, or revision (a commit hash or Hugging Face revision for models). Include the SHA-256 checksum for model files. |
| Source | The canonical URL of the project or model card. |
| License | The SPDX identifier where one exists, otherwise the license name with a link to the license text. |
| Copyright | The copyright holders, as stated by the component. |
| Redistribution requirements | What redistribution requires, for example including the license text or a NOTICE file, or providing source code. |
| Restrictions | Use restrictions such as non-commercial clauses, acceptable-use policies, attribution requirements for generated output, or regional limits. |

Also state how the project uses the component:

- **Distributed:** included in this repository or in a release artifact.
- **Required at runtime:** installed by the user, for example through a package manager, but not distributed by the project.
- **Referenced:** downloaded or used by the user by following project documentation or scripts.

## Licensing considerations

- **Compatibility with Apache-2.0.**
  - Permissive licenses (MIT, BSD, ISC, Apache-2.0) are compatible. Their copyright notices and license texts must be kept.
  - Weak copyleft licenses (LGPL, MPL-2.0) need case-by-case review of how the component is used and distributed.
  - Strong copyleft licenses (GPL, AGPL) are not compatible with distributing a combined work under Apache-2.0. Such code is never copied into the repository, and using such a component at all, even as an optional dependency, requires a maintainer decision.
  - Licenses with use restrictions, such as non-commercial clauses, limit how the component and its output may be used. Record those restrictions explicitly.
  - Raise any doubt with the maintainer before adding the component.
- **NOTICE files.** When the project redistributes an Apache-2.0 component that has its own NOTICE file, the attribution notices from that file must be carried along, as section 4(d) of the Apache License requires. Record them in the component's entry and, if the component is bundled, add them to the project's [NOTICE](NOTICE) file.
- **Separate obligations.** Every component's obligations (attribution, license text, source availability, use restrictions) apply in full, regardless of the project's own license. Distributions that bundle third-party components must meet each component's terms.
- **Model weights and voices** often have their own licenses, which may differ from the license of the inference code that runs them. Record both.
- **Generated audio** may be subject to the terms of the model or voice that produced it. Check those terms before publishing samples.
- **Verify licenses at the primary source**, such as the license file in the repository or the model card, and record the URL you checked. Do not rely on memory or on third-party summaries.

## Entry template

Copy this block into the appropriate section above:

```markdown
| Component | Version | Source | License | Copyright | Redistribution requirements | Restrictions |
|---|---|---|---|---|---|---|
| example-package | 1.2.3 | <https://example.org/example-package> | MIT | Example Authors | Include the license text | None |
```
