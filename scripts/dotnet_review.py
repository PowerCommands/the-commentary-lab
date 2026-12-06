# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Generate matched inference and natural-speech comparisons for POC 05."""

import argparse
import hashlib
import html
import json
import random
import wave
from io import BytesIO
from pathlib import Path

import numpy as np

from commentary_lab.expression import ExpressionProfile, SpeechSegment

from .benchmark_optimization import BUNDLE
from .build_dotnet_runtime import DEFAULT_OUTPUT
from .expression_cases import DYNAMIC, PRIMARY, PRONUNCIATION, TEXT_CASES, Case
from .runtime_client import RuntimeClient, case_request
from .validate_runtime import _validate_wav

VOICES = ("am_michael", "bm_george", "bf_emma", "af_heart")
RECORDINGS = Path("output/audio/poc-05")
PRONUNCIATION_PROBES = {
    "names": "Dr. Nguyen met Saoirse, Siobhan, and Maya Brown in Worcester.",
    "numbers": "The 21st runner paid $1,234.56 for 3.75 kilograms at 50%.",
    "dates-and-times": "Meet me on 06/12/2026 at 8:05 a.m. or at 17:45 on March 3rd.",
    "acronyms": "The BBC, NASA, and the U.S. team met Dr. Lee on St. James Street.",
    "homographs": "Please read the report I read yesterday. They record a record every week.",
    "accent": "The schedule covers the route past the garage, the herb garden, and the last dance.",
    "contractions": "I'd have stayed if you'd asked. They can't believe we're already here.",
    "unfamiliar-words": "We named the device Qzxwv and the new city Zyvraq. The second test is ready.",
    "punctuation": "“Wait,” she said. You’re sure? Well… I suppose so!",
}


def _cases() -> list[Case]:
    probes = [Case("linguistics", key, key.replace("-", " ").capitalize(), "English frontend probe",
                   text, (SpeechSegment(text),), ExpressionProfile(), "Same text in both runtimes",
                   "Listen for normalization, pronunciation, phrasing, and pauses.")
              for key, text in PRONUNCIATION_PROBES.items()]
    return [*PRIMARY, *PRONUNCIATION, TEXT_CASES[2], TEXT_CASES[4], DYNAMIC[-1], *probes]


def _pcm(data: bytes) -> np.ndarray:
    _validate_wav(data)
    with wave.open(BytesIO(data), "rb") as audio:
        return np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").astype(np.float64) / 32768


def _metrics(samples: np.ndarray) -> dict:
    # Measure complete 10 ms windows at -50 dBFS RMS, retaining positions for pause comparisons.
    frames = samples.size // 240
    windows = samples[:frames * 240].reshape(frames, 240)
    quiet = np.sqrt(np.mean(windows ** 2, axis=1)) <= 10 ** (-50 / 20)
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    return {"samples": samples.size, "seconds": samples.size / 24000,
            "peak": float(np.max(np.abs(samples))), "rms": float(np.sqrt(np.mean(samples ** 2))),
            "quiet_windows_10ms": int(np.count_nonzero(quiet)),
            "quiet_runs_10ms": edges.reshape(-1, 2).tolist()}


def _comparison(reference: bytes, candidate: bytes) -> dict:
    a, b = _pcm(reference), _pcm(candidate)
    result = {"python": _metrics(a), "dotnet": _metrics(b), "wav_identical": reference == candidate,
              "duration_delta_seconds": (b.size - a.size) / 24000}
    if a.size == b.size:
        delta = (b - a) * 32768
        energy = np.linalg.norm(a) * np.linalg.norm(b)
        result.update({"pcm_changed_samples": int(np.count_nonzero(delta)),
                       "pcm_max_difference_lsb": float(np.max(np.abs(delta))),
                       "pcm_rms_difference_lsb": float(np.sqrt(np.mean(delta ** 2))),
                       "waveform_cosine_similarity": float(np.dot(a, b) / energy) if energy else None})
    return result


def _render(reference: RuntimeClient, candidate: RuntimeClient,
            case: Case, voice: str, output: Path, rng: random.Random) -> dict:
    request = case_request(case, voice, phonemes=True)
    python, python_wav = reference.synthesize(**request)
    dotnet, dotnet_wav = candidate.synthesize(**request)
    exact_request = {**request, "segments": [
        {"phoneme_chunks": chunks, "speed": part["speed"], "pause_after_ms": part["pause_after_ms"]}
        for chunks, part in zip(python["phonemes"], request["segments"], strict=True)
    ]}
    forced, exact_wav = candidate.synthesize(**exact_request)
    if forced["phonemes"] != python["phonemes"] or forced["pause_frames"] != python["pause_frames"]:
        raise ValueError(f"Exact-input comparison failed to preserve the inputs for {case.name}, {voice}.")
    if dotnet["pause_frames"] != python["pause_frames"]:
        raise ValueError(f"The .NET worker changed explicit pause lengths for {case.name}, {voice}.")

    filenames = {}
    source = {"python": python_wav, "dotnet": dotnet_wav, "exact": exact_wav}
    for engine, wav in source.items():
        name = f"wav/{rng.getrandbits(64):016x}.wav"
        (output / name).write_bytes(wav)
        filenames[engine] = name
    return {"case": case.name, "group": case.group, "label": case.label, "voice": voice,
            "segments": request["segments"], "speed": request["speed"], "fade_ms": request["fade_ms"],
            "pause_frames": python["pause_frames"], "files": filenames,
            "sha256": {engine: hashlib.sha256(wav).hexdigest() for engine, wav in source.items()},
            "python_phonemes": python["phonemes"], "dotnet_phonemes": dotnet["phonemes"],
            "phonemes_identical": python["phonemes"] == dotnet["phonemes"],
            "end_to_end": _comparison(python_wav, dotnet_wav),
            "matched_inference": _comparison(python_wav, exact_wav)}


def _page(records: list[dict], output: Path, *, blind: bool) -> None:
    intro = ("Listen to both takes before opening the identified page. "
             "Compare pronunciation, timing, prosody, and expression."
             if blind else "The third track feeds Python's exact phoneme chunks to the .NET worker. "
                           "The natural-text tracks use each worker's own English frontend.")
    rng = random.Random(505)
    parts = ["""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>POC 05 listening comparison</title>
<style>
body { font: 1rem/1.5 system-ui, sans-serif; max-width: 62rem; margin: 2rem auto; padding: 0 1rem }
article { border-top: 1px solid #8886; padding: 1rem 0 }
h2 { font-size: 1.15rem }
.takes { display: grid; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr)); gap: 1rem }
audio { width: 100%; margin-top: .3rem }
pre { white-space: pre-wrap }
</style>
<h1>POC 05 listening comparison</h1>""", f"<p>{intro}</p>"]
    link = "index.html" if blind else "blind.html"
    parts.append(f'<p><a href="{link}">{"Identified comparison" if blind else "Blind comparison"}</a></p>')
    for row in records:
        title = html.escape(f"{row['label']} — {row['voice']}")
        text = html.escape(" ".join(part["text"] for part in row["segments"]))
        parts.append(f'<article><h2>{title}</h2><p>{text}</p><div class="takes">')
        engines = ["python", "dotnet"] if blind else ["python", "dotnet", "exact"]
        if blind:
            rng.shuffle(engines)
        labels = ["Take A", "Take B"] if blind else ["Python FP32", ".NET FP32", ".NET with Python phonemes"]
        for engine, label in zip(engines, labels, strict=True):
            waveform = row["files"][engine]
            parts.append(f'<div>{label}<br><audio controls preload="none" src="{waveform}"></audio></div>')
        parts.append("</div>")
        if not blind:
            def phones(key: str) -> str:
                return html.escape("\n".join(" | ".join(part) for part in row[key]))

            parts.append(f"<details><summary>Phoneme chunks</summary><pre>Python: {phones('python_phonemes')}"
                         f"\n.NET: {phones('dotnet_phonemes')}</pre></details>")
        parts.append("</article>")
    parts.append("</html>")
    output.write_text("\n".join(parts) + "\n", encoding="utf-8")


def verify(output: Path) -> int:
    """Verify that both pages resolve and the generated audio matches its inventory."""
    records = json.loads((output / "comparisons.json").read_text(encoding="utf-8"))
    pages = [(output / page).read_text(encoding="utf-8") for page in ("index.html", "blind.html")]
    inventory = {name for row in records["samples"] for name in row["files"].values()}
    if inventory != {path.relative_to(output).as_posix() for path in (output / "wav").glob("*.wav")}:
        raise ValueError("The WAV inventory differs from the comparison records.")
    for row in records["samples"]:
        for engine, name in row["files"].items():
            wav = (output / name).read_bytes()
            _validate_wav(wav)
            if hashlib.sha256(wav).hexdigest() != row["sha256"][engine]:
                raise ValueError(f"WAV checksum mismatch for {name}.")
            if name not in pages[0] or (name in pages[1]) != (engine != "exact"):
                raise ValueError(f"Unexpected playback references for {name}.")
    return len(inventory)


def generate(python_bundle: Path, dotnet_bundle: Path, output: Path, cpu: str) -> None:
    """Render a fixed cohort with the prioritized voices and document the comparison."""
    (output / "wav").mkdir(parents=True)
    rng = random.Random(27105)
    arguments = () if cpu == "default" else ("--cpu-profile", cpu)
    records = []
    with RuntimeClient(python_bundle, arguments=arguments) as reference, RuntimeClient(
        dotnet_bundle, arguments=arguments
    ) as candidate:
        for client in (reference, candidate):
            client.expect("starting")
            client.expect("ready")
        for case in _cases():
            voices = VOICES if case.group in {"profiles", "pronunciation", "dynamic-pacing"} else VOICES[:2]
            for voice in voices:
                records.append(_render(reference, candidate, case, voice, output, rng))
            print(f"Rendered {case.name}.", flush=True)
        reference.shutdown()
        candidate.shutdown()
    payload = {"cpu_profile": cpu, "sample_rate": 24000, "samples": records}
    (output / "comparisons.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
    _page(records, output / "index.html", blind=False)
    _page(records, output / "blind.html", blind=True)


def main() -> int:
    """Generate or verify the local POC 05 comparisons."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("samples", "verify"))
    parser.add_argument("--python-bundle", type=Path, default=BUNDLE)
    parser.add_argument("--dotnet-bundle", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--output", type=Path, default=RECORDINGS)
    parser.add_argument("--cpu-profile", choices=("default", "balanced", "low-impact", "performance"),
                        default="balanced")
    args = parser.parse_args()
    if args.mode == "samples":
        generate(args.python_bundle, args.dotnet_bundle, args.output, args.cpu_profile)
    print(f"Verified {verify(args.output)} WAVs and both comparison pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
