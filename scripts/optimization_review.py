# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Generate and validate local identified and blind Kokoro listening comparisons."""

import argparse
import json
import random
import wave
from collections import Counter
from html import escape
from pathlib import Path
from shutil import move
from tempfile import TemporaryDirectory

import numpy as np

from commentary_lab.kokoro import DEFAULT_MODEL_DIR

from .benchmark_optimization import BUNDLE, REFERENCE, model_files, worker_args
from .evaluate_kokoro import DIAGNOSTICS, PASSAGES, SAMPLES
from .expression_cases import DYNAMIC, PRIMARY
from .expression_review import _PageAudio, inspect_wav
from .runtime_client import RuntimeClient, case_request
from .runtime_regression import VOICES

OUTPUT = Path("output/audio/poc-04")
REPEAT = {"neutral", "pronunciation", "combined"}
MODEL_FLAGS = {"model_q8f16.onnx": ("--graph", "disabled", "--no-spin")}
CASES = {
    **{case.name: (case.label, case.original, case)
       for case in (*PRIMARY, next(case for case in DYNAMIC if case.name == "combined"))},
    "short": ("Short reaction", PASSAGES["short"], None),
    "long": ("Longer presentation", SAMPLES["C-statistics"], None),
    "numbers": ("Names and digits", DIAGNOSTICS["names-and-digits"], None),
    "pronunciation": ("Names with pronunciation overrides",
                      DIAGNOSTICS["names-and-digits-normalized"], None),
}


def _levels(path: Path, segments: list[int], pauses: list[int]) -> dict:
    with wave.open(str(path), "rb") as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float64)
    position = 0
    bounds = []
    for frames, pause in zip(segments, [*pauses, 0], strict=True):
        above = np.flatnonzero(np.abs(samples[position:position + frames]) >= 33)
        if not len(above):
            raise ValueError(f"No signal above −60 dBFS in a speech segment of {path.name}.")
        bounds.append({"leading_silence_frames": int(above[0]),
                       "trailing_silence_frames": int(frames - 1 - above[-1])})
        position += frames + pause
    return {
        "peak_dbfs": float(20 * np.log10(np.max(np.abs(samples)) / 32768)),
        "rms_dbfs": float(20 * np.log10(np.sqrt(np.mean(samples ** 2)) / 32768)),
        "segment_edge_silence": bounds,
    }


def _render(client: RuntimeClient, staging: Path, model: str, key: str, voice: str) -> dict:
    _, text, case = CASES[key]
    request = (case_request(case, voice, phonemes=True) if case else
               {"voice": voice, "text": text, "include_phonemes": True})
    try:
        result, wav = client.synthesize(**request)
    except (TimeoutError, ValueError) as error:
        raise ValueError(f"{key} with {voice}: {error}") from error
    filename = f"{key}-{voice}.wav"
    local = staging / filename
    local.write_bytes(wav)
    frames, pauses = result["segment_frames"], result["pause_frames"]
    expected_pauses = [part.pause_after_ms * 24 for part in case.segments[:-1]] if case else []
    if result["voice"] != voice or pauses != expected_pauses:
        raise ValueError(f"Voice or explicit pause disagrees with the request for {filename}.")
    duplicate = None
    if key in REPEAT:
        repeated, another = client.synthesize(**request)
        duplicate = another == wav and repeated["phonemes"] == result["phonemes"]
    inspection = inspect_wav(local, frames, pauses)
    if inspection["audio_seconds"] != result["audio_seconds"]:
        raise ValueError(f"Reported duration disagrees with {filename}.")
    return {"case": key, "voice": voice, "model": model, "request": request,
            "path": f"{Path(model).stem}/{filename}", "phonemes": result["phonemes"],
            "segment_frames": frames, "pause_frames": pauses, "repeat_identical": duplicate,
            **inspection, **_levels(local, frames, pauses)}


def _page(output: Path, samples: list[dict], blind: bool) -> None:
    randomizer = random.Random(404)
    sections = []
    for key, (title, original, _) in CASES.items():
        rows = []
        for voice in VOICES:
            takes = [row for row in samples if (row["case"], row["voice"]) == (key, voice)]
            if blind:
                randomizer.shuffle(takes)
            choices = []
            answer = []
            for index, row in enumerate(takes, start=1):
                model = row["model"]
                name = "FP32 reference" if model == REFERENCE else escape(model)
                if model in MODEL_FLAGS:
                    name += " · graph passes disabled"
                label = f"Take {index}" if blind else name
                choices.append(
                    f'<div><strong>{label}</strong>'
                    f'<audio controls preload="none" src="{escape(row["path"], quote=True)}" '
                    f'aria-label="{voice}, {label}"></audio></div>'
                )
                answer.append(f"<li>Take {index} · {name}</li>")
            reveal = (
                f"<details><summary>Reveal model names</summary><ul>{''.join(answer)}</ul></details>"
                if blind else ""
            )
            rows.append(f"<section><h3>{voice}</h3><div class='takes'>{''.join(choices)}</div>"
                        f"{reveal}</section>")
        sections.append(f"<details><summary>{escape(title)}</summary><p>{escape(original)}</p>"
                        f"{''.join(rows)}</details>")
    mode = "Blind comparison" if blind else "Identified comparison"
    other = '<a href="index.html">Identified comparison</a>' if blind else (
        '<a href="blind.html">Blind comparison</a> · <a href="guide.json">Measurements and inputs</a>'
    )
    page = output / ("blind.html" if blind else "index.html")
    page.write_text(f"""<!doctype html>
<!-- Copyright 2027 PowerCommands -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{mode} · Kokoro-82M</title>
<style>
body {{ font: 16px/1.5 system-ui, sans-serif; color: #172528; background: #f5f6f3; margin: 0 }}
header {{ color: white; background: #142a2a; padding: 1.5rem max(1rem, calc((100% - 68rem)/2)) }}
h1 {{ margin: .25rem 0; font-size: clamp(1.7rem, 5vw, 2.8rem) }}
main {{ max-width: 68rem; margin: auto; padding: 1rem }}
main > details {{ background: white; border: 1px solid #d5ded7; border-radius: .6rem;
                  padding: 1rem; margin-bottom: .7rem }}
summary {{ color: #155950; cursor: pointer; font-weight: 650 }}
.takes {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: .8rem }}
.takes div {{ background: #f5f6f3; border-radius: .4rem; padding: .65rem }}
audio {{ width: 100%; margin-top: .35rem; display: block }}
a {{ color: #155950 }}
</style></head>
<body><header><p>The Commentary Lab · POC 04</p><h1>{mode}</h1></header>
<main><nav>{other}</nav><p>Keep playback volume fixed. Compare naturalness, pronunciation,
emphasis, pacing, voice consistency, and pauses for the same passage and voice.</p>
{''.join(sections)}</main></body></html>
""", encoding="utf-8")


def verify(output: Path) -> int:
    """Verify both pages and all WAVs against their recorded controls and measurements."""
    guide = json.loads((output / "guide.json").read_text(encoding="utf-8"))
    samples = guide["samples"]
    expected = Counter((model, key, voice) for model in guide["models"]
                       for key in CASES for voice in VOICES)
    if Counter((s["model"], s["case"], s["voice"]) for s in samples) != expected:
        raise ValueError("The matched listening corpus is incomplete.")
    for page in ("index.html", "blind.html"):
        reader = _PageAudio()
        reader.feed((output / page).read_text(encoding="utf-8"))
        if Counter(reader.paths) != Counter(row["path"] for row in samples):
            raise ValueError(f"Unexpected audio references in {page}.")
    for row in samples:
        path = output / row["path"]
        metrics = {**inspect_wav(path, row["segment_frames"], row["pause_frames"]),
                   **_levels(path, row["segment_frames"], row["pause_frames"])}
        if any(row[key] != value for key, value in metrics.items()):
            raise ValueError(f"Measurements disagree with {row['path']}.")
        if (row["case"] in REPEAT) != isinstance(row["repeat_identical"], bool):
            raise ValueError(f"Missing repeatability results for {row['path']}.")
    return len(samples)


def generate(
    bundle: Path, model_dir: Path, output: Path, models: list[str], *, extend: bool = False,
) -> None:
    """Save matched audio and report exports that fail initialization or synthesis."""
    output.mkdir(parents=True, exist_ok=True)
    samples, completed, failures = [], [], {}
    if extend:
        verify(output)
        previous = json.loads((output / "guide.json").read_text(encoding="utf-8"))
        samples, completed, failures = previous["samples"], previous["models"], previous["failures"]
        flags = previous.get("worker_flags", {})
        if any(flags.get(model, []) != list(MODEL_FLAGS.get(model, ())) for model in completed):
            raise ValueError("Existing takes use different worker settings. Generate a fresh review.")
    with TemporaryDirectory(dir=output) as temp:
        work = Path(temp)
        for model in dict.fromkeys([REFERENCE, *models]):
            if model in completed:
                continue
            staging = work / Path(model).stem
            staging.mkdir()
            arguments = worker_args(model, model_dir, work) + MODEL_FLAGS.get(model, ())
            try:
                with RuntimeClient(bundle, arguments=arguments, response_timeout=45) as client:
                    client.expect("starting")
                    _, ready = client.receive()
                    if ready["event"] != "ready":
                        client.process.wait(timeout=20)
                        raise ValueError(client.diagnostics().strip() or ready["message"])
                    rows = [_render(client, staging, model, key, voice)
                            for key in CASES for voice in VOICES]
                    client.shutdown()
            except (TimeoutError, ValueError) as error:
                if model == REFERENCE:
                    raise
                failures[model] = str(error)
                print(f"{model}: {error}", flush=True)
                continue
            destination = output / staging.name
            destination.mkdir(exist_ok=True)
            for audio in staging.iterdir():
                move(audio, destination / audio.name)
            samples.extend(rows)
            completed.append(model)
            failures.pop(model, None)
            print(f"{model}: generated {len(rows)} matched WAVs.", flush=True)
    reference = {(row["case"], row["voice"]): row for row in samples if row["model"] == REFERENCE}
    for row in samples:
        baseline = reference[row["case"], row["voice"]]
        row["phonemes_match_reference"] = row["phonemes"] == baseline["phonemes"]
        row["duration_delta_seconds"] = row["audio_seconds"] - baseline["audio_seconds"]
        row["segment_duration_ratio"] = [
            frames / original for frames, original in
            zip(row["segment_frames"], baseline["segment_frames"], strict=True)
        ]
    (output / "guide.json").write_text(json.dumps(
        {"models": completed, "failures": failures, "blind_seed": 404, "samples": samples,
         "worker_flags": {model: MODEL_FLAGS.get(model, ()) for model in completed}},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for blind in (False, True):
        _page(output, samples, blind)


def main() -> int:
    """Run the standalone listening corpus or verify an existing package."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("samples", "verify"))
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--model", choices=model_files(), action="append")
    parser.add_argument("--extend", action="store_true",
                        help="Verify and retain existing takes while adding selected models.")
    args = parser.parse_args()
    if args.mode == "samples":
        generate(args.bundle, args.model_dir, args.output, args.model or model_files(),
                 extend=args.extend)
    print(f"Verified {verify(args.output)} WAVs and both listening pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
