# Third-Party Notices

This file records third-party components used by or distributed with The Commentary Lab, together with their licenses and obligations.

The project itself is licensed under the [Apache License, Version 2.0](LICENSE) (copyright notice in [NOTICE](NOTICE)). That license covers only the project's own work. Third-party software, model weights, voice assets, datasets, and generated audio are separate works under their own licenses and terms. Those terms apply independently of the project license and in addition to it, and they are recorded here. The project never relicenses third-party material.

## Current components

POC 02 reuses the POC 01 Kokoro, voice, and Misaki assets below. The offline review page uses browser-native audio controls. Its synthesized WAVs stay in the local, ignored output directory.

### Distributed in this repository

| Component | Version | Source | License | Copyright | Redistribution requirements | Restrictions |
|---|---|---|---|---|---|---|
| GitHub `.gitignore` template (Visual Studio) | Snapshot taken when the repository was created; upstream commit not recorded | <https://github.com/github/gitignore> | CC0-1.0 | GitHub, Inc. and contributors (public domain dedication) | None | None |

The Visual Studio template forms the first part of [.gitignore](.gitignore). The project-specific rules after it were written for this project.

### Runtime dependencies

Installed separately by the user. The project distributes its source only. Exact Windows package versions, including indirect dependencies, are in [constraints-windows.txt](constraints-windows.txt).

| Component | Version | Source | License | Copyright | Redistribution requirements | Restrictions |
|---|---|---|---|---|---|---|
| ONNX Runtime | 1.23.0 | [Release license](https://github.com/microsoft/onnxruntime/blob/v1.23.0/LICENSE) and [third-party notices](https://github.com/microsoft/onnxruntime/blob/v1.23.0/ThirdPartyNotices.txt) | MIT | Microsoft Corporation | Keep the license and bundled notices | None in MIT terms |
| NVIDIA CUDA and cuDNN runtime wheels | CUDA 12.9 series and cuDNN 9.10.2.21. See the [constraints](constraints-windows.txt) for individual pins. | [CUDA terms](https://docs.nvidia.com/cuda/eula/index.html), [cuDNN terms](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.10.2/reference/eula.html) | NVIDIA SDK proprietary terms | NVIDIA Corporation | The CUDA attachment and cuDNN terms specify redistributable files and conditions. | Optional CUDA extra for compatible NVIDIA hardware |
| NumPy | 2.2.6 | [Release license](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt) and the wheel's `LICENSE.txt` | BSD-3-Clause plus bundled licenses | NumPy Developers and bundled component authors | Keep the wheel's license and bundled notices, including OpenBLAS, LAPACK, and the GCC runtime exception | No endorsement under BSD-3-Clause |
| Misaki | 0.9.4 | [Published wheel](https://pypi.org/project/misaki/0.9.4/) and [license](https://github.com/hexgrad/misaki/blob/main/LICENSE) | Apache-2.0 | hexgrad and contributors | Preserve license and applicable attribution notices | None in Apache-2.0 terms |
| spaCy | 3.8.11 | [Release license](https://github.com/explosion/spaCy/blob/v3.8.11/LICENSE) | MIT | Explosion and contributors | Keep license and copyright notices | None in MIT terms |
| num2words | 0.5.14 | [Release source and license header](https://github.com/savoirfairelinux/num2words/blob/v0.5.14/num2words/__init__.py) | LGPL-2.1-or-later | Taro Ogawa and Savoir-faire Linux | If bundled, meet LGPL source, notice, and library replacement requirements | POC 01 imports the separately installed, unmodified package for number expansion |
| typer-slim and Click | 0.20.1 and 8.3.1 | [Typer release](https://pypi.org/project/typer-slim/0.20.1/) and [Click release](https://pypi.org/project/click/8.3.1/) | MIT and BSD-3-Clause | Typer contributors and Pallets | Keep licenses and copyright notices | None beyond their license terms |
| setuptools and wheel | 80.9.0 and 0.45.1 | [setuptools release](https://pypi.org/project/setuptools/80.9.0/) and [wheel release](https://pypi.org/project/wheel/0.45.1/) | MIT | Python Packaging Authority and contributors | Keep licenses and bundled notices if distributed | Build tooling |

Indirect dependencies retain the notices shipped with their individual distributions. In particular, `certifi` is MPL-2.0 and `tqdm` carries MPL-2.0 and MIT terms. Preserve the covered files and satisfy the applicable source-availability terms if bundling them. [certifi release license](https://github.com/certifi/python-certifi/blob/2026.11.20/LICENSE), [tqdm release license](https://github.com/tqdm/tqdm/blob/v4.70.1/LICENCE).

The DirectML experiment used ONNX Runtime DirectML 1.23.0 and its bundled DirectML 1.15.4 binary. ONNX Runtime is MIT, and the DirectML redistributable has separate Microsoft terms for use and redistribution on Windows and Xbox. The provider failed during inference on the test machine. [Microsoft ONNX Runtime license](https://github.com/microsoft/onnxruntime/blob/v1.23.0/LICENSE), [DirectML 1.15.4 binary terms](https://www.nuget.org/packages/Microsoft.AI.DirectML/1.15.4/License).

The tested NumPy Windows wheel includes OpenBLAS with a statically linked GCC runtime under GPL-3.0 with the GCC Runtime Library Exception. That exception permits eligible linked binaries under independent terms. The wheel is obtained from its publisher and used as a separate library. [GCC Runtime Library Exception](https://www.gnu.org/licenses/gcc-exception-3.1.html).

### Models, voices, and datasets

Referenced assets are downloaded explicitly. The Kokoro download manifest records the SHA-256 of the graph, tokenizer, and each of the 28 English voice packs. [Kokoro asset checksums](scripts/kokoro-sha256.txt).

| Component | Version | Source | License | Copyright | Redistribution requirements | Restrictions |
|---|---|---|---|---|---|---|
| Kokoro-82M FP32 ONNX graph, tokenizer, and English voice packs | v1.0, `1939ad2a8e416c0acfeecc08a694d14ef25f2231` | [Pinned ONNX export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231), [original model and attribution](https://huggingface.co/hexgrad/Kokoro-82M) | Apache-2.0 as declared by the publishers | hexgrad and contributors, ONNX Community export | Keep the license and attribution notices and mark modifications when redistributing | The original model card lists CC BY training-data credits. The English voice catalogue lists no separate voice-level conditions for the selected packs. |
| spaCy English tagger `en_core_web_sm` | 3.8.0, SHA-256 `1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85` | [Explosion release and data sources](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0) | MIT | Explosion | Keep license and attribution notices | None in the model release terms |

### POC 01 licensing assessment

- **Local experimentation.** The installed Kokoro assets and English tagger are licensed for local use. Misaki's published `0.9.4` wheel runs English phonemization with its lexicon and spaCy when configured with `fallback=None`. The `misaki[en]` extra and the `kokoro-onnx` wrapper can install an eSpeak NG loader, so this setup installs the required packages individually. The eSpeak NG engine itself is GPL-3.0-or-later and would require a maintainer decision before use. [eSpeak NG license](https://github.com/espeak-ng/espeak-ng#license-information), [Kokoro ONNX wrapper dependencies](https://github.com/thewh1teagle/kokoro-onnx/blob/main/pyproject.toml).
- **Standalone redistribution.** A bundle would need the upstream licenses and applicable attributions for its wheels, weights, and voices. Keep `num2words` replaceable and satisfy its LGPL terms. Review the native DLL notices and file-level obligations of the exact bundle.
- **Integration into another application.** The project license permits proprietary integration under Apache-2.0 conditions. Use the same component-specific terms for every runtime or asset you integrate. Adding a GPL eSpeak NG library could change the obligations when a combined application is distributed. [GNU GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html).
- **Generated speech.** The upstream model card and English catalogue specify no additional output-license term for these voices. Publication still depends on rights to the input and the content of the rendered speech, including applicable voice or likeness rights. The model's Apache-2.0 notice describes the model assets. [Kokoro model card](https://huggingface.co/hexgrad/Kokoro-82M), [voice catalogue](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md).

## POC 03 local distribution

The Windows x64 prototype is assembled locally. The ZIP preserves package license files and notices, including ONNX Runtime's `ThirdPartyNotices.txt`, the NumPy wheel notices, the spaCy tagger's `LICENSES_SOURCES`, and the Kokoro model and voice attributions. `runtime-packages.json` inventories the selected packages and `file-sha256.txt` inventories the installed files. [Build input sources and hashes](scripts/runtime-inputs.txt), [model and voice hashes](scripts/kokoro-sha256.txt).

| Component | Version | Source and copyright | License and redistribution obligations |
|---|---|---|---|
| CPython for Windows x64 | 3.10.11 embeddable distribution | Python Software Foundation, BeOpen, CNRI, CWI, and bundled component authors. [Python release](https://www.python.org/downloads/release/python-31011/), [Windows packaging documentation](https://docs.python.org/3.10/using/windows.html#the-embeddable-package). | PSF and historical Python terms plus bundled licenses. Keep the upstream archive's `python/LICENSE.txt` and note that packaging changes the module search path. The file also includes bundled OpenSSL and libffi notices. |
| App-local Microsoft Visual C++ runtime | 14.44.35211 x64 | Microsoft Corporation. [Microsoft app-local deployment](https://learn.microsoft.com/en-us/cpp/windows/choosing-a-deployment-method), [Microsoft redistribution list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution). | Microsoft license terms for distributable code. The ZIP includes the unmodified `msvcp140.dll`, `msvcp140_1.dll`, `vcruntime140.dll`, and `vcruntime140_1.dll` with the signed installer's English runtime terms. A publisher must have redistribution rights under the applicable Visual Studio terms. The Windows Universal CRT is provided by the target OS. |
| Misaki English lexicons | Four US and GB gold and silver JSON resources from Misaki 0.9.4 | hexgrad and contributors. [Published package](https://pypi.org/project/misaki/0.9.4/), [English dictionary loader](https://github.com/hexgrad/misaki/blob/main/misaki/en.py). | The wheel's Apache-2.0 text is included. The published package and repository provide no separate origin and license statement for each of the four English dictionaries. Confirm the provenance and any additional notices independently before public redistribution. |
| spaCy English tagger and statistical resources | 3.8.0 | Explosion and resource authors. [Release](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0), [training data metadata](https://github.com/explosion/spacy-models/blob/master/meta/en_core_web_sm-3.8.0.json). | MIT for the published pipeline. Preserve its license and source attributions, including the upstream WordNet terms. The bundle contains the released pipeline, with no copy of the OntoNotes corpus. |
| Kokoro model, tokenizer, and English voice packs | v1.0 at the ONNX revision listed above | hexgrad, ONNX Community, and credited contributors. [Pinned model card](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231), [original model card](https://huggingface.co/hexgrad/Kokoro-82M/blob/f3ff3571791e39611d31c381e3a41a3af07b4987/README.md), [voice catalogue](https://huggingface.co/hexgrad/Kokoro-82M/blob/f3ff3571791e39611d31c381e3a41a3af07b4987/VOICES.md). | The publishers declare Apache-2.0. The archive carries the license text and original model, dataset, and voice attributions. No voice-specific terms were identified in the catalogue for the 28 English assets. |
| FlatBuffers and docopt | 25.12.19 and 0.6.2 | Google and FlatBuffers contributors, and Vladimir Keleshev and docopt contributors. [FlatBuffers license](https://github.com/google/flatbuffers/blob/v25.12.19/LICENSE), [docopt published source](https://pypi.org/project/docopt/0.6.2/#files). | Apache-2.0 and MIT respectively. The prototype adds the upstream license for the FlatBuffers wheel and the source and license for docopt, which installs from an sdist. |

`num2words` 0.5.14, `certifi` 2026.11.20, and `tqdm` 4.70.1 remain unpacked and replaceable. Their exact upstream source archives are included under `licenses/source/`, along with the release license texts carried by their installed files. A compatible replacement for `num2words` can be installed in `packages/num2words` by the recipient. The original bundle checksum listing describes the delivered files. `requests` retains its Apache-2.0 NOTICE under its distribution metadata. Other transitive packages retain their upstream license and attribution files, including the licenses of components vendored in setuptools. [LGPL text](https://github.com/savoirfairelinux/num2words/blob/v0.5.14/COPYING), [certifi MPL-2.0](https://github.com/certifi/python-certifi/blob/2026.11.20/LICENSE), [tqdm terms](https://github.com/tqdm/tqdm/blob/v4.70.1/LICENCE).

The package builder uses Python's standard-library ZIP tools and Windows' `expand.exe`. The available PyInstaller, Nuitka, and managed ONNX alternatives were evaluated without adding them as dependencies. The example consumes the protocol using the .NET base class library. It is built separately and is outside the runtime ZIP. [PyInstaller license](https://pyinstaller.org/en/stable/license.html), [Nuitka project](https://github.com/Nuitka/Nuitka), [.NET runtime license](https://github.com/dotnet/runtime/blob/main/LICENSE.TXT).

Public redistribution remains open pending dictionary provenance, the distributor's Microsoft rights, and a final binary-by-binary review of bundled native notices and any corresponding-source obligations, including the NumPy wheel's native libraries. The current ZIP is a local validation artifact.

## POC 04 experimental model exports

The seven experimental ONNX exports come from ONNX Community's Kokoro-82M v1.0 conversion of hexgrad/Kokoro-82M at revision `1939ad2a8e416c0acfeecc08a694d14ef25f2231`. The conversion's model card declares Apache-2.0. The optional downloader checks the publisher's SHA-256 for each file before installation. The existing tokenizer and English voice packs come from the same revision and keep their original notices. [Publisher and license](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/blob/1939ad2a8e416c0acfeecc08a694d14ef25f2231/README.md), [pinned asset files](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231/onnx), [reference checksums](scripts/kokoro-sha256.txt), [experimental checksums](scripts/kokoro-variants-sha256.txt).

The variants are used in local development and can be included one at a time in a reproducible local evaluation archive. Preserve the upstream terms, attribution, and Apache-2.0 notices on redistribution. The Microsoft runtime, dictionary provenance, and component-specific native and corresponding-source questions described above apply to each archive. The optional trim preserves package metadata and distribution notice and source files.

## POC 05 native .NET runtime

These components are assembled into a local Windows x64 evaluation ZIP. The project keeps the full supplied notices and the model and voice attributions in the ZIP. [Pinned input verification and dependency inventory](scripts/build_dotnet_runtime.py).

| Component | Version | Source | License | Copyright | Redistribution requirements | Restrictions |
|---|---|---|---|---|---|---|
| Microsoft .NET runtime for Windows x64 | 10.0.15, built with SDK 10.0.201 | [NuGet runtime pack](https://www.nuget.org/packages/Microsoft.NETCore.App.Runtime.win-x64/10.0.15), [dotnet/runtime release](https://github.com/dotnet/runtime/tree/v10.0.15) | MIT, with component-specific terms in its notices | .NET Foundation and contributors | Preserve package license and third-party notices. Review native notices and applicable source obligations for a release. | Self-contained deployment uses an application-local copy. Track servicing updates. |
| ONNX Runtime native CPU and managed C# API | 1.23.0, both packages | [Native NuGet package](https://www.nuget.org/packages/Microsoft.ML.OnnxRuntime/1.23.0), [managed NuGet package](https://www.nuget.org/packages/Microsoft.ML.OnnxRuntime.Managed/1.23.0), [upstream MIT license](https://github.com/microsoft/onnxruntime/blob/v1.23.0/LICENSE) | MIT, with component-specific terms in package notices | Microsoft Corporation | Preserve the license and third-party notices from both packages. Audit compiled third-party code and any corresponding-source requirements for the Windows x64 binaries. | Windows native CRT terms apply independently. |
| System.Numerics.Tensors | 9.0.0, managed ONNX Runtime dependency | [NuGet package](https://www.nuget.org/packages/System.Numerics.Tensors/9.0.0), [dotnet/runtime license](https://github.com/dotnet/runtime/blob/v9.0.0/LICENSE.TXT) | MIT, with package notices | .NET Foundation and contributors | Preserve package license and third-party notices. | None in MIT terms. |
| uccharan C ABI and embedded phonemization data | 1.2.1, official Windows x64 DLL | [Pinned C release](https://github.com/cB-Sigma/uccharan/releases/tag/v1.2.1), [license](https://github.com/cB-Sigma/uccharan/blob/v1.2.1/LICENSE), [notices](https://github.com/cB-Sigma/uccharan/blob/v1.2.1/NOTICE), [data provenance](https://github.com/cB-Sigma/uccharan/blob/v1.2.1/DATA_LICENSES.md) | Apache-2.0 for the code as published, with attributed data including CMUdict (BSD-2-Clause) and CLDR (Unicode License v3) | Abhinav Gautam and uccharan contributors, hexgrad for Misaki, Carnegie Mellon University for CMUdict, and other holders named upstream | Preserve the complete `LICENSE`, `NOTICE`, and `DATA_LICENSES.md`. Review the embedded data's sources and terms before redistribution. | English Kokoro mode embeds the four Misaki 0.9.4 lexicons with incomplete source provenance. Published data notices also cover eSpeak-derived output tables and other embedded languages. |
| Microsoft Visual C++ x64 app-local CRT | 14.44.35211.0, installer SHA-256 `cc0ff0eb1dc3f5188ae6300faef32bf5beeba4bdd6e8e445a9184072096b713b` | [Pinned installer](scripts/runtime-inputs.txt), [Microsoft redistribution rules](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-180) | Microsoft Visual C++ 2022 redistributable terms | Microsoft Corporation | Keep the installer terms and verify applicable REDIST files and distributor rights for app-local binaries. | Redistribution is subject to Microsoft's license terms. |
| Kokoro-82M FP32 ONNX, tokenizer, and 28 English voice packs | v1.0 at `1939ad2a8e416c0acfeecc08a694d14ef25f2231` | [Pinned export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231), [per-file SHA-256](scripts/kokoro-sha256.txt) | Apache-2.0 as declared by the publishers | hexgrad and contributors, ONNX Community export | Keep the license, model cards, data credits, and voice attributions. Mark any modifications as required. | The pinned voice catalogue lists no separate conditions for the selected packs. |

ONNX Runtime 1.23.0 is shared with the Python reference to isolate the implementation comparison. .NET 10 is a supported LTS line. uccharan provides Kokoro-native symbols and both accents through a single app-local dependency. Its pinned C build uses the default features with embedded English and Kokoro resources. Its download feature is opt-in. The archive uses neither optional Wiktionary-derived packs nor the upstream development tools. [C ABI configuration](https://github.com/cB-Sigma/uccharan/blob/v1.2.1/crates/uccharan-capi/Cargo.toml), [release build](https://github.com/cB-Sigma/uccharan/blob/v1.2.1/.github/workflows/release.yml), [.NET support policy](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core).

The archive uses the publisher's C ABI binary and the provenance and attribution files from that same release. The upstream notice says eSpeak NG was used as a program to produce some readings and that its GPL code, rules and dictionary files were excluded. That is an upstream assertion. Confirm the origin and license of the embedded Misaki entries and any rights or obligations attached to derived data. The ONNX Runtime notice lists Eigen under MPL-2.0 and includes Microsoft's route to corresponding source. Before publishing, verify that the source route covers the exact compiled files in the Windows CPU build and ensure recipients can obtain any covered source. Resolve Microsoft redistribution eligibility and qualify a serviced ONNX Runtime build before shipping any archive in a game or other product. [Misaki dictionary provenance issue](https://github.com/hexgrad/misaki/issues/113), [uccharan attribution](https://github.com/cB-Sigma/uccharan/blob/v1.2.1/NOTICE), [ONNX Runtime third-party notices](https://github.com/microsoft/onnxruntime/blob/v1.23.0/ThirdPartyNotices.txt).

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
