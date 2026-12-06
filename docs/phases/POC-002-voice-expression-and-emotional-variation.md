# POC 02 – Voice Expression and Emotional Variation

## 1. Executive summary

POC 02 investigates how text preparation, speech rate, and segment assembly change Kokoro-82M's delivery in commentary and presentation. The offline package verifies 28 matched primary takes and 76 diagnostics. Rates and explicit pauses changed timing repeatably. Capitalizing one test word left all four waveforms unchanged. Qualitative human listening identified two primary voices for continued expressive work.

## 2. Initial state

POC 01 provided a local English synthesis CLI, a checksum-verified FP32 Kokoro export with 28 English voices, a 24 kHz mono WAV writer, and CPU benchmark data. It identified dictionary-only pronunciation gaps and showed that rate and punctuation could change audio duration. Human listening after POC 01 selected the four voices used in this experiment. [POC 01 report](POC-001-local-speech-synthesis-with-kokoro-82m.md).

| Voice | Accent | Gender |
|---|---|---|
| `af_heart` | American English | Female |
| `am_michael` | American English | Male |
| `bf_emma` | British English | Female |
| `bm_george` | British English | Male |

## 3. Work performed

### Contextual samples

Each profile uses its own passage and the four voices receive identical text, rates, and segment boundaries for that passage. A comparison across profiles includes a change in wording and scenario. Use the diagnostic pairs to attribute changes to specific controls.

| Profile | Intention and scenario | Configuration |
|---|---|---|
| Neutral | Balanced, factual introduction of a guest | Declarative sentences at 1.00× |
| Conversational | Approachable introduction to a studio visit | Contractions and a question at 0.98× |
| Excited | Energetic reaction to a rover unexpectedly starting to move | Exclamations and short reactions at 1.05× |
| Dramatic | Deliberate announcement of a selection | Two segments at 0.94×, 550 ms of inserted silence, 5 ms fades |
| Urgent | Immediate reaction to a decisive boxing moment | Three segments at 1.12×, 1.03×, and 1.08×, with 150 and 250 ms of inserted silence and 5 ms fades |
| Disappointed | Restrained reaction to a close loss | Subdued wording and commas at 0.95× |
| Analytical | Calm, authoritative explanation of a performance | Contrasting clauses and an explanatory conclusion at 0.98× |

### Matched diagnostics

| Group | Takes per voice | Comparison |
|---|---:|---|
| Text and speech rate | 10 | Default against comma removal, comma-to-ellipsis, first-period-to-exclamation, final-period-to-question, joining the last two sentences, capitalization of `quiet`, two word substitutions, and default-rate controls at 0.85× and 1.15× |
| Pronunciation | 2 | Dictionary-only `Siobhan` against the same text with a Misaki phoneme annotation |
| Segmentation and dynamic pacing | 7 | One complete call against four equally paced calls, then 150 or 600 ms of inserted silence, optional 5 ms join fades, segment-specific rates, and all three controls combined |

The sentence-length variant keeps the spoken words and replaces the final sentence boundary with a comma. The word-choice control changes `quiet` to `silent` and `signal` to `cue`. The pronunciation override changes how the written name is passed to the phonemizer, while the intended words stay the same. The dynamic variants reuse the same four phrases and their punctuation.

Each diagnostic was synthesized twice in one local session. The guide records whether waveform samples and segment lengths matched exactly, plus each take's PCM hash, duration, and phoneme chunks. Inserted pause spans are checked for sample-exact length and all-zero PCM. For each join, the guide records the largest immediate sample jump across the boundary or either edge of inserted silence. These values describe editing and timing. Listening is required to judge audible clicks, amplitude changes, voice identity, intonation, and continuity.

### Listening package

- `output/audio/poc-02/index.html` groups primary takes by profile and diagnostic takes by condition and voice. Open it directly in a browser.
- `output/audio/poc-02/guide.json` contains the sample ID, voice, intent, original text, exact synthesis input per segment, applied techniques, expected perceptual effect, relative audio path, phoneme strings, rate, fades, and measured properties.
- `output/audio/poc-02/profiles/<voice>/<profile>.wav` contains the primary listening set.
- `output/audio/poc-02/diagnostics/<group>/<voice>/<condition>.wav` contains the controlled experiments.

Compare voices on the same passage. For each diagnostic, keep the voice fixed and compare adjacent conditions with a consistent playback level. Score the applicable criteria on a scale of 1 (poor), 2 (weak), 3 (adequate), 4 (good), or 5 (excellent). Include naturalness, emotional credibility, expressiveness, intonation, emphasis, rhythm, pacing, voice consistency, pronunciation, transition quality, and suitability for commentary and presentation. Record the sample IDs, listener and playback setup, and examples of audible changes. Duration, inserted silence, PCM peaks, and computational cost are measured separately.

### Changed files

- Added the [expression configuration and rendering module](../../src/commentary_lab/expression.py), [experiment corpus](../../scripts/expression_cases.py), [evaluation entry point](../../scripts/evaluate_expression.py), [listening guide and page generator](../../scripts/expression_review.py), and [offline tests](../../tests/test_expression.py).
- Added this phase report and the [benchmark report](../benchmarks/2026-12-06-kokoro-expression-cpu.md).
- Updated the [Kokoro speed limits](../../src/commentary_lab/kokoro.py) so both synthesis paths reference the same supported range. Updated the [README](../../README.md), [architecture](../architecture/overview.md), [changelog](../../CHANGELOG.md), [third-party notices](../../THIRD_PARTY_NOTICES.md), [phase index](README.md), [benchmark index](../benchmarks/README.md), and [output instructions](../../output/README.md).

## 4. Decisions

- **Expression configuration.** `render_expression(engine.synthesize, text_or_segments, voice=..., profile=...)` accepts a named delivery preset or an immutable custom `ExpressionProfile`. A `SpeechSegment` can override rate and insert silence before the next segment. Rates span 0.5× to 2.0×. The layer accepts integer pauses up to 10 seconds and fades up to 100 ms. It keeps caller-authored text, explicit segment boundaries, and voice selection independent of the preset. The experiments use measured rate changes and exact pause insertion as a basis for keeping this small layer.
- **Assembly.** Every explicit segment uses the same voice and CPU synthesis session. Within a segment, normal Kokoro chunking still applies. Assembly retains the native format and uses optional linear fade-outs and fade-ins at joins. Each fade is capped at half its segment's length. Native leading and trailing silence remains in the output, so the audible gap can exceed the inserted silence. Loudness, pitch, and timestamps are left as produced by the model.
- **Controls.** The rate, selected voice, Misaki-derived phonemes, pause length, and fades are concrete inputs or transformations. Text prompts, punctuation, and the delivery presets approximate expression through those controls. Kokoro receives no expression label or separate emotion setting. The pronunciation test uses the English Usage example from the locally installed Misaki 0.9.4 package metadata.
- **Licensing.** The phase uses the POC 01 runtime packages and verified assets. The audio page uses built-in browser playback and the generated files stay local. [Third-party notices](../../THIRD_PARTY_NOTICES.md).

## 5. Validation results

### Reproduction

From the repository root with the [existing CPU environment and assets](../../README.md#getting-started):

```powershell
.\.venv\Scripts\python.exe scripts/download_kokoro.py --verify-only
.\.venv\Scripts\python.exe -m scripts.evaluate_expression samples
.\.venv\Scripts\python.exe -m scripts.evaluate_expression verify
Invoke-Item output/audio/poc-02/index.html
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

See the [CPU benchmark report](../benchmarks/2026-12-06-kokoro-expression-cpu.md) for timing commands, configuration, and raw output paths.

### Objective audio observations

All 104 takes contained signal and passed the mono 24 kHz PCM16 format, duration, and relative file path checks. All 76 diagnostic repeats matched their first floating-point waveform sample for sample in the same process. One take, `profiles-conversational-bf_emma`, reached a PCM rail at two frames. No normalization or trimming was applied.

| Technique | Observation across the four voices |
|---|---|
| Comma removal | All four outputs shortened by 50–125 ms. |
| Ellipsis | All four phoneme strings and waveforms changed, with total duration changes of −25 to +25 ms. Total duration cannot locate a hesitation after the word. |
| Exclamation and question | Exclamation shortened all four takes by 50–175 ms. Question changed all four waveforms and shortened three by 75–125 ms. Intonation and emphasis remain listening judgments. |
| Sentence boundary | Combining two sentences changed all four waveforms. The duration changes ranged from −125 to +100 ms. |
| Capitalization | Capitalizing `quiet` yielded identical phonemes and PCM to the default for all four voices. Avoid relying on all-caps stress for this word. |
| Word choice | The substitutions changed all waveforms and shortened these takes by 150–200 ms. The substituted words contribute to the difference. |
| Speech rate | At 0.85×, the same words took 475–525 ms longer. At 1.15×, they took 375–475 ms less. All eight speed variants retained the reference phonemes. |
| Pronunciation annotation | Both dictionaries omitted `Siobhan` in the default. The explicit `ʃəvˈɔn` phones reached the model and added 150–625 ms across the voices. The annotated pronunciation should be reviewed by ear. |
| Explicit segmentation | Four calls at the default rate added 1.300–2.625 s of waveform duration before any explicit pause. Preserving the model's segment edges yields longer boundary silences. |
| Pause insertion | 150 ms and 600 ms inserted exactly 3,600 and 14,400 silent frames. Their duration difference was exactly 10,800 frames in every voice. |
| Segment-specific rates | The reaction at 1.13× shortened by 100–175 ms versus the 1.00× segmented take. The other segments shifted independently. |
| Join fades | Immediate PCM jumps were zero at all tested joins, including unfaded joins. The 5 ms fades had no measurable effect on duration or immediate jumps. Compared with the unfaded 600 ms condition, they changed two or three frames by one PCM count for three voices and left `bm_george` bit-identical. This experiment provides little evidence for applying fades by default. |
| Combined dynamic pacing | The rate overrides, 620 ms of inserted silence, and fades produced 11.470–13.595 s of audio depending on voice. The intentional timing changes are reproducible. The naturalness of the transition into analysis still needs listening. |

In the contextual passages, `Chen` and `Rivera` produced unknown-token markers in both accent dictionaries. `Taylor` also failed in the British dictionary. The final passages use `Brown` and `Jordan`, and the eight affected primary takes were regenerated. The separate `Siobhan` diagnostic retains the dictionary failure intentionally.

The primary grid's duration in seconds was measured for every voice/profile pair.

| Profile | `af_heart` | `am_michael` | `bf_emma` | `bm_george` |
|---|---:|---:|---:|---:|
| Neutral | 7.250 | 7.925 | 6.800 | 7.875 |
| Conversational | 7.650 | 8.900 | 7.600 | 8.400 |
| Excited | 6.700 | 7.475 | 6.525 | 7.350 |
| Dramatic | 8.600 | 9.700 | 8.600 | 9.800 |
| Urgent | 7.375 | 8.225 | 8.025 | 8.350 |
| Disappointed | 7.075 | 8.050 | 7.100 | 7.900 |
| Analytical | 9.700 | 10.700 | 9.525 | 10.375 |

### Human listening observations

The maintainer provided these qualitative observations after comparing delivery across the tested profiles. The phase record contains no numerical scores, playback setup, or per-take listener notes.

| Voice | Listening observation | Decision |
|---|---|---|
| `am_michael` | Good expressive delivery | Retain as a primary voice |
| `bm_george` | Good expressive delivery | Retain as a primary voice |
| `bf_emma` | Suitable for further evaluation | Continue evaluation and development |
| `af_heart` | Predominantly neutral delivery across the tested profiles | Deprioritize for expression experiments and retain as an available voice |

### Performance

On the representative `af_heart` passage, a warm single call took 1.894 s at the median. Four flat-rate calls took 2.050 s, and the combined condition took 2.065 s. The first waveform inside the provider arrived at 0.680 s in the flat segmented case. Assembly stayed below 1 ms in the measured runs. The same-text POC 01 medium reference took 2.280 s in POC 02 versus 2.457 s in the earlier benchmark. Three fresh POC 02 processes recorded a 0.752 s median model initialization and a 974.85 MiB median peak working set across these cases. [Benchmark report and ranges](../benchmarks/2026-12-06-kokoro-expression-cpu.md).

### Automated validation

| Command or procedure | Result |
|---|---|
| `python scripts/download_kokoro.py --verify-only` | All 30 assets passed SHA-256 verification. |
| `python -m pip check` | No broken requirements. |
| `python -m scripts.evaluate_expression --help` | Listed the three supported modes and local path options. |
| `python -m scripts.evaluate_expression verify` | Verified 28 primary takes, 76 diagnostics, exact pause spans, and all page audio references against the local WAV files and current corpus. |
| PowerShell `[System.Media.SoundPlayer]::new($_.FullName).Load()` for each WAV under `output/audio/poc-02/` | Windows audio loading succeeded for all 104 files. |
| `python -m unittest discover -s tests -v` | All 12 tests passed, including all six POC 01 tests. An initial test fixture shifted the expected pause by only one frame, which landed in the deliberate zero-valued edge fade. The corrected test shifts into signal and verifies that the check rejects non-silent frames. |
| Chrome headless `--dump-dom` against the local `file:` review URL | The browser child process failed in the Windows sandbox. A retry using in-process rendering timed out. Page-reference and WAV verification succeeded independently. |
| `git diff --check` and `git check-ignore output/audio/poc-02/index.html output/audio/poc-02/profiles/af_heart/neutral.wav output/benchmarks/kokoro-expression-cpu-1.json` | No whitespace errors in the tracked diff. Listening and benchmark artifacts were ignored. |

To exercise the full CPU sample run with Python network calls blocked, the generation ran through `runpy` with an audit hook. The hook allows reading the local host name and rejects DNS lookups, connection attempts, and datagram sends. An initial hook blocked all socket audit events and stopped at a local host-name lookup. The tightened hook allowed the complete run, as well as the eight regenerated primary takes.

```powershell
@'
import runpy
import sys

def deny_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname",
                 "socket.gethostbyaddr", "socket.sendto"}:
        raise RuntimeError(f"Unexpected network operation: {event}")

sys.addaudithook(deny_network)
runpy.run_module("scripts.evaluate_expression", run_name="__main__")
'@ | .\.venv\Scripts\python.exe - samples
```

## 6. Known limitations

- Emotional credibility, naturalness, pronunciation quality, voice suitability, and the perceptible effects of joins require human listening. Increased rate measures pacing only. A shorter or different waveform alone cannot establish that the delivery sounds more excited or urgent.
- Each script represents one instance of its profile. The controlled comparisons isolate changes on a small corpus and apply to these four voices, the pinned runtime and model, and the selected texts.
- Separating text changes the context available to each call. Kokoro also selects style rows by phoneme length. Segmentation can affect prosody or perceived voice identity even while the voice ID is held constant. Edge fades reduce immediate waveform jumps and do not restore sentence-level prosody.
- The assembly output is a complete in-memory passage. First-chunk timing measures waveform availability inside the provider. Playback through the page uses exported WAV files.

## 7. Outstanding questions

Where do independent segments interrupt the rhythm, and when does a deliberate pause improve the reading? Which inputs best show the range of `bf_emma`?

## 8. Recommended next phase

Carry the same passages into POC 03. Prioritize `am_michael`, `bm_george`, and `bf_emma` in the listening comparison and retain `af_heart` for direct comparison with the CPU benchmark. Use the single-call and dynamic controls to decide where latency justifies explicit segment boundaries.
