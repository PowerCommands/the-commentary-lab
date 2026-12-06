# POC 01 – Local Speech Synthesis with Kokoro-82M

## 1. Executive summary

The local Python CLI synthesizes American or British English speech to native-rate 24 kHz mono WAV. The experiment produced 26 listening files and measured CPU performance. Across three inputs, median warm synthesis took 0.202–0.221 seconds per second of audio. The RTX 5090 reached both GPU providers, which failed during model execution. [CPU and GPU benchmark report](../benchmarks/2026-12-06-kokoro-82m.md).

## 2. Initial state

The repository had initialization documentation and an empty source and test layout. Python 3.10.6 x64 was the interpreter available through `py -0p`. NVIDIA's driver recognized the RTX 5090.

## 3. Work performed

- Added the [CLI and Kokoro implementation](../../src/commentary_lab/), the [package specification](../../pyproject.toml), and the [pinned Windows dependencies](../../constraints-windows.txt).
- Added the [asset downloader](../../scripts/download_kokoro.py) and [checksum manifest](../../scripts/kokoro-sha256.txt), a [sample and benchmark script](../../scripts/evaluate_kokoro.py), and [offline tests](../../tests/test_kokoro.py).
- Updated the [README](../../README.md), [changelog](../../CHANGELOG.md), [architecture overview](../architecture/overview.md), [third-party notices](../../THIRD_PARTY_NOTICES.md), [model instructions](../../models/README.md), and the phase and benchmark indexes. Added this report and the benchmark report. No tracked files were deleted.

From the repository root, follow the [PowerShell setup](../../README.md#getting-started), then run:

```powershell
.\.venv\Scripts\commentary-tts.exe --text 'Welcome to The Commentary Lab.' --voice af_heart --speed 1.0 --output output/audio/welcome.wav
.\.venv\Scripts\commentary-tts.exe --list-voices
```

### Listening samples

`output/audio/poc-01/` contains the same neutral, sports, and statistics scripts at 1.00× for six voices. The sample generator preserves the model's sample rate and writes uncompressed PCM, without effects or enhancement. The full English catalogue contains 11 American female, 9 American male, 4 British female, and 4 British male voices. [Kokoro voice catalogue](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md).

| Group | Sampled voices |
|---|---|
| American female | `af_heart`, `af_bella` |
| American male | `am_fenrir`, `am_michael` |
| British female | `bf_emma` |
| British male | `bm_george` |

The sports samples for `af_heart` and `bm_george` also have 0.85× and 1.15× versions. For `af_heart`, durations at 0.85×, 1.00×, and 1.15× were 12.750, 11.450, and 10.525 seconds. For `bm_george` they were 13.725, 12.400, and 11.175 seconds. Across all six voices at 1.00×, sports takes ranged from 10.700 to 12.550 seconds.

In `diagnostics/`, the punctuated and unpunctuated passages lasted 3.700 and 3.425 seconds. This measures a duration difference. The files are available to compare the perceived pauses and delivery. The voice, naturalness, intelligibility, and expressiveness assessments are reserved for the maintainer's listening session.

The three reference scripts reached the phonemizer with no unknown-token markers for either English accent. In the names and digits diagnostic, `Round 2` expanded to “round two,” while the American pipeline emitted unknown markers for `Siobhan`, parts of `O'Connor`, and the colon in `8:05`. The companion diagnostic uses explicit Misaki phonemes for the names and writes the time as “eight oh five.” It phonemized without unknown markers. These are observations of phoneme strings, rather than a listening assessment.

## 4. Decisions

- **Python and tooling.** CPython 3.10 x64 was selected because the Windows wheels resolved and reproduced on the installed 3.10.6 interpreter. `venv`, pip with pinned constraints, and setuptools provide the setup. The tests use `unittest` and the code follows PEP 8. `typer-slim` 0.24.0 led to a missing `click` import in spaCy. Pinning 0.20.1 supplies the required Click dependency through package metadata.
- **Implementation.** The FP32 ONNX Community export with ONNX Runtime 1.23.0 uses a small inference path and published model and voice assets. Misaki 0.9.4 and spaCy 3.8.11 with the 3.8.0 English tagger handle US and UK phonemization. NumPy 2.2.6 handles the model tensors and PCM conversion, and `num2words` 0.5.14 provides number expansion. The tokenizer and data are local. The runtime checks for the English tagger before creating Misaki's phonemizer, whose upstream constructor would otherwise try to install it.
- **Licensing.** The selected ONNX export and English voice assets are Apache-2.0. The independent runtime packages and asset attribution are recorded in [third-party notices](../../THIRD_PARTY_NOTICES.md#poc-01-licensing-assessment), including LGPL obligations for `num2words`, the GCC Runtime Library Exception within the NumPy wheel, and NVIDIA terms for the optional CUDA stack. This implementation uses the dictionary-based Misaki path with spaCy and leaves the GPL-3.0-or-later eSpeak NG dependency out of the installation.

## 5. Validation results

| Command or procedure | Result |
|---|---|
| `python -m pip install -c constraints-windows.txt -e '.[cpu]' $tagger` using the pinned tagger URL in the README and a fresh Python 3.10 environment | Installed successfully. `python -m pip check` reported no broken requirements in the fresh and working CPU environments. |
| Initial dependency resolution with `python -m pip install --dry-run --only-binary=:all:` and the CPU package pins | Failed because `docopt` 0.6.2 is available as a source distribution. The documented setup installs it from that release. |
| `py -3.10 scripts/download_kokoro.py` and `python scripts/download_kokoro.py --verify-only` | Downloaded and subsequently verified 30 assets, including 28 voice packs, against the SHA-256 manifest. |
| `commentary-tts --list-voices` and CPU `commentary-tts --text 'Welcome to The Commentary Lab.' --voice bm_george --speed 1.15 --output output/audio/cli-cpu.wav` | Listed 28 entries and generated a valid WAV with outbound network access restricted. |
| `python -m unittest discover -s tests -v` | Six tests passed without model access. |
| `python scripts/evaluate_kokoro.py samples` and the normalized names diagnostic | Generated the six-by-three reference grid, four speed variations, and four diagnostics. Header and PCM inspection found 26 non-silent, uncompressed mono 24 kHz PCM16 files and one sample at a PCM rail. |
| `python scripts/evaluate_kokoro.py benchmark --output "output/benchmarks/kokoro-cpu-$run.json"`, with `$run` from 1 through 3 in separate processes | Median model load was 0.797 seconds and first short synthesis was 1.573 seconds. Median peak working set was about 1,396 MiB. The 579-character passage emitted 35.825 seconds of audio in two chunks, with median total synthesis of 7.913 seconds. |
| `commentary-tts --text 'Welcome to The Commentary Lab.' --voice bm_george --speed 1.15 --device gpu --output output/audio/cli-gpu.wav` with the experimental DirectML and CUDA environments | Both failed during model execution. DirectML returned invalid parameter on `ConvTranspose`. CUDA reported `cudaErrorNoKernelImageForDevice` on a `Split` operator. The benchmark report records provider and library versions. |

## 6. Known limitations

- The phase measured a working CPU path. The tested RTX 5090 configurations could not produce GPU audio or a GPU performance comparison.
- Inference chunks are capped at 400 phoneme tokens to leave room for the model's context and avoid unusually long utterances. A separate 2,319-character CPU probe generated 141.650 seconds of audio across seven chunks. The maximum usable passage length and the perceptible effects of chunk boundaries remain unmeasured. The CLI assembles a complete file before returning.
- Dictionary-only phonemization can skip unknown words or parts of names and warns with their count. Pronunciation of domain names, abbreviations, and formatted numerals should be tested alongside the intended scripts.

## 7. Outstanding questions

The maintainer's listening comparison will determine which voices and rates suit neutral narration and commentary, and whether the dictionary-only pronunciation limits matter for the intended inputs.

## 8. Recommended next step

Listen to the six matched voices, the speed variants, and the pronunciation diagnostics. Use those observations to select a baseline voice and rate before expanding the corpus or re-testing with a Windows ONNX Runtime build that supports the RTX 5090's kernel architecture.
