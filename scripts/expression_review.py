# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Write and verify the offline POC 02 review page and listening guide."""

import json
import wave
from collections import Counter
from collections.abc import Sequence
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from commentary_lab.kokoro import SAMPLE_RATE

from .expression_cases import DIAGNOSTICS, PRIMARY, VOICES, configuration

GROUPS = {
    "profiles": "Expression profiles",
    "text-and-rate": "Text and speech rate",
    "pronunciation": "Pronunciation",
    "dynamic-pacing": "Segmentation and dynamic pacing",
}

CRITERIA = (
    "Naturalness, emotional credibility, expressiveness, intonation, emphasis, rhythm, "
    "pacing, voice consistency, pronunciation, transition quality, and suitability for "
    "commentary and presentation."
)


def inspect_wav(
    path: Path, segment_frames: Sequence[int], pauses: Sequence[int]
) -> dict:
    """Verify native PCM and exact inserted silence, then measure join discontinuities."""
    import numpy as np

    if (
        len(pauses) != len(segment_frames) - 1
        or any(frames <= 0 for frames in segment_frames)
        or any(pause < 0 for pause in pauses)
    ):
        raise ValueError(f"Invalid frame accounting for {path}.")
    try:
        with wave.open(str(path), "rb") as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (
                1, 2, SAMPLE_RATE, "NONE",
            ):
                raise ValueError(f"Expected a mono 24 kHz PCM16 WAV at {path}.")
            frames = wav.getnframes()
            raw = wav.readframes(frames)
    except (wave.Error, EOFError) as error:
        raise ValueError(f"Invalid WAV at {path}: {error}") from error
    pcm = np.frombuffer(raw, dtype="<i2").astype(np.int32)
    if frames != sum(segment_frames) + sum(pauses) or pcm.size != frames or not pcm.any():
        raise ValueError(f"Frame duration or audio signal verification failed for {path}.")
    join_jumps = []
    end = 0
    for speech_frames, pause in zip(segment_frames[:-1], pauses, strict=True):
        end += speech_frames
        start = end + pause
        if pcm[end:start].any():
            raise ValueError(f"Expected {pause} silent frames at frame {end} in {path}.")
        # Measure the immediate jump on either side of inserted silence.
        join_jumps.append(
            max(abs(int(pcm[end] - pcm[end - 1])), abs(int(pcm[start] - pcm[start - 1])))
        )
        end = start
    return {
        "audio_frames": frames,
        "audio_seconds": frames / SAMPLE_RATE,
        "pcm_sha256": sha256(raw).hexdigest(),
        "rail_frames": int(np.count_nonzero((pcm == -32768) | (pcm == 32767))),
        "join_jumps_pcm16": join_jumps,
    }


def _sample_html(sample: dict) -> str:
    configuration = sample["configuration"]
    segments = "".join(
        f'<li>{escape(part["text"])} <span class="settings">'
        f'{part["speed"]:.2f}× · {part["pause_after_ms"]} ms inserted after</span></li>'
        for part in configuration["segments"]
    )
    return (
        f'<article><h4>{escape(sample["voice"])}</h4>'
        f'<audio controls preload="none" src="{escape(sample["path"], quote=True)}" '
        f'aria-label="{escape(sample["label"] + " · " + sample["voice"], quote=True)}"></audio>'
        f'<div class="settings">{sample["audio_seconds"]:.3f} s · '
        f'{len(configuration["segments"])} synthesis call(s)</div>'
        '<details class="config"><summary>Synthesis input and settings</summary>'
        f'<p class="settings">{escape(sample["id"])}<br>'
        f'Base rate {configuration["base_speed"]:.2f}× · '
        f'Join fade {configuration["fade_ms"]} ms</p><ol>{segments}</ol></details></article>'
    )


def _condition_html(samples: list[dict]) -> str:
    case = samples[0]
    return (
        f'<section class="condition"><h3>{escape(case["label"])}</h3>'
        f'<p><strong>{escape(case["intended"])}</strong> · {escape(case["technique"])}</p>'
        f'<p>{escape(case["expected"])}</p>'
        f'<p class="original">{escape(case["original"])}</p>'
        f'<div class="takes">{"".join(map(_sample_html, samples))}</div></section>'
    )


def _review_html(samples: list[dict]) -> str:
    nav = "".join(f'<a href="#{key}">{label}</a>' for key, label in GROUPS.items())
    matched = {}
    for sample in samples:
        matched.setdefault((sample["group"], sample["condition"]), []).append(sample)
    sections = []
    for group, label in GROUPS.items():
        conditions = "".join(
            _condition_html(matched[group, case.name])
            for case in PRIMARY + DIAGNOSTICS if case.group == group
        )
        sections.append(f'<section id="{group}"><h2>{label}</h2>{conditions}</section>')
    return f"""<!doctype html>
<!-- Copyright 2027 PowerCommands -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>POC 02 Listening Review | The Commentary Lab</title>
<style>
:root {{ color-scheme: light; color: #172528; background: #f5f6f3; font: 16px/1.5 system-ui, sans-serif; }}
body {{ margin: 0; }}
header {{ background: #142a2a; color: #fff; padding: 2rem max(1.25rem, calc((100% - 78rem) / 2)); }}
h1 {{ font-size: clamp(2rem, 5vw, 3.2rem); line-height: 1.1; margin: .25rem 0 1rem; }}
header p {{ margin: 0; }}
main {{ max-width: 78rem; margin: auto; padding: 1.25rem; }}
nav {{ display: flex; flex-wrap: wrap; gap: .75rem 1.5rem; margin: 0 0 1.5rem; }}
a {{ color: #155950; text-underline-offset: .2em; }}
h2 {{ font-size: 1.75rem; margin-top: 2rem; }}
h3 {{ margin: 0; }}
p {{ margin: .45rem 0; }}
.criteria {{ max-width: 72ch; }}
.condition {{ margin: 1rem 0; padding: 1rem; background: #fff; border: 1px solid #d5ded7; border-radius: .65rem; }}
.original {{ border-left: .2rem solid #87a79c; padding: .2rem .75rem; margin: .85rem 0; }}
.takes {{ display: grid; gap: .85rem; grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr)); }}
article {{ min-width: 0; padding: .75rem; background: #f0f4f0; border-radius: .4rem; overflow-wrap: anywhere; }}
h4 {{ margin: 0 0 .4rem; }}
audio {{ width: 100%; display: block; }}
.settings {{ font-size: .88rem; color: #3c5550; }}
summary {{ cursor: pointer; color: #155950; }}
.config {{ margin-top: .5rem; }}
.config ol {{ margin: .5rem 0 0; padding-left: 1.25rem; }}
.config li + li {{ margin-top: .4rem; }}
.config li span {{ display: block; }}
</style>
</head>
<body>
<header><p>The Commentary Lab · POC 02</p><h1>Voice Expression Listening Review</h1>
<p>28 primary takes across four voices. Matched diagnostics follow the profile grid.</p></header>
<main>
<nav aria-label="Review sections">{nav}<a href="guide.json">Listening guide (JSON)</a></nav>
<details class="criteria" open>
<summary>Scoring guide</summary>
<p>Compare the four voices on the same passage. For diagnostics, keep the voice fixed and compare conditions.</p>
<p>Score the criteria that apply. {CRITERIA}</p>
<p>1 Poor · 2 Weak · 3 Adequate · 4 Good · 5 Excellent. Record the sample ID, playback setup, and heard examples.</p>
<p>File duration, inserted silence, and waveform measurements are objective. Rate the intended delivery and audible transitions by ear.</p>
</details>
{"".join(sections)}
</main>
</body>
</html>
"""


def write_review(output: Path, samples: list[dict]) -> None:
    """Generate an offline HTML page and an exact, machine-readable guide."""
    guide = {
        "sample_rate_hz": SAMPLE_RATE,
        "channels": 1,
        "criteria": CRITERIA,
        "scale": {1: "Poor", 2: "Weak", 3: "Adequate", 4: "Good", 5: "Excellent"},
        "samples": samples,
    }
    (output / "guide.json").write_text(
        json.dumps(guide, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "index.html").write_text(_review_html(samples), encoding="utf-8")


class _PageAudio(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.paths: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "audio":
            path = attributes.get("src")
            if not path or "controls" not in attributes:
                raise ValueError("Every review audio player needs controls and a source.")
            self.paths.append(path)
        if tag in {"script", "iframe", "link"} or (tag != "audio" and "src" in attributes):
            raise ValueError(f"Unexpected resource in the offline review page: {tag}.")


def verify_package(output: Path) -> tuple[int, int]:
    """Verify the complete case grid, local page references, and persisted WAV properties."""
    guide = json.loads((output / "guide.json").read_text(encoding="utf-8"))
    samples = guide["samples"]
    cases = {(case.group, case.name): case for case in PRIMARY + DIAGNOSTICS}
    inventory = Counter((sample["group"], sample["condition"], sample["voice"]) for sample in samples)
    expected = Counter((group, name, voice) for group, name in cases for voice in VOICES)
    if inventory != expected or len({sample["id"] for sample in samples}) != len(samples):
        raise ValueError("The listening guide is missing takes or contains duplicate samples.")
    if (guide["channels"], guide["sample_rate_hz"]) != (1, SAMPLE_RATE):
        raise ValueError("The listening guide must describe native mono 24 kHz audio.")
    page = _PageAudio()
    page.feed((output / "index.html").read_text(encoding="utf-8"))
    expected_paths = Counter()
    for sample in samples:
        group, condition, voice = sample["group"], sample["condition"], sample["voice"]
        case = cases[group, condition]
        pauses = [part.pause_after_ms * SAMPLE_RATE // 1000 for part in case.segments[:-1]]
        if (
            sample["original"] != case.original
            or sample["configuration"] != configuration(case.segments, case.profile)
            or sample["inserted_pause_frames"] != pauses
        ):
            raise ValueError(f"Stale or incorrect synthesis configuration for {sample['id']}.")
        relative = (
            Path("profiles", voice, f"{condition}.wav") if group == "profiles"
            else Path("diagnostics", group, voice, f"{condition}.wav")
        )
        if sample["path"] != relative.as_posix():
            raise ValueError(f"Incorrect relative WAV path for {sample['id']}.")
        expected_paths[sample["path"]] += 1
        properties = inspect_wav(
            output / relative, sample["segment_frames"], sample["inserted_pause_frames"],
        )
        if any(sample[key] != value for key, value in properties.items()):
            raise ValueError(f"WAV properties differ from the guide for {sample['id']}.")
    if Counter(page.paths) != expected_paths:
        raise ValueError("The review page audio sources differ from the listening guide.")
    return len(PRIMARY) * len(VOICES), len(DIAGNOSTICS) * len(VOICES)
