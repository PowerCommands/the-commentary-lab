# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Generate matched inference and natural-speech comparisons for the .NET worker."""

import argparse
import hashlib
import html
import json
import random
import wave
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path

import numpy as np

from commentary_lab.expression import ExpressionProfile, SpeechSegment

from .benchmark_dotnet_runtime import PYTHON_BUNDLE
from .build_dotnet_runtime import DEFAULT_OUTPUT
from .expression_cases import DYNAMIC, PRIMARY, PRONUNCIATION, TEXT_CASES, Case
from .runtime_client import RuntimeClient, case_request
from .validate_runtime import _validate_wav

VOICES = ("am_michael", "bm_george", "bf_emma", "af_heart")
RECORDINGS = Path("output/audio/poc-05")
OVERRIDE_PROBES = {"names", "unfamiliar-words", "application-dictionary"}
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
            "pcm_rail_samples": int(np.count_nonzero((samples == -1) | (samples == 32767 / 32768))),
            "quiet_windows_10ms": int(np.count_nonzero(quiet)),
            "quiet_runs_10ms": edges.reshape(-1, 2).tolist()}


def _comparison(reference: bytes, candidate: bytes, labels: tuple[str, str] = ("python", "dotnet")) -> dict:
    a, b = _pcm(reference), _pcm(candidate)
    result = {labels[0]: _metrics(a), labels[1]: _metrics(b), "wav_identical": reference == candidate,
              "duration_delta_seconds": (b.size - a.size) / 24000}
    if a.size == b.size:
        delta = (b - a) * 32768
        energy = np.linalg.norm(a) * np.linalg.norm(b)
        signal_power = float(np.mean(a ** 2))
        noise_power = float(np.mean((b - a) ** 2))
        result.update({"pcm_changed_samples": int(np.count_nonzero(delta)),
                       "pcm_max_difference_lsb": float(np.max(np.abs(delta))),
                       "pcm_rms_difference_lsb": float(np.sqrt(np.mean(delta ** 2))),
                       "pcm_snr_db": float(10 * np.log10(signal_power / noise_power))
                       if signal_power and noise_power else None,
                       "waveform_cosine_similarity": float(np.dot(a, b) / energy) if energy else None})
    return result


def _render(reference: RuntimeClient, candidate: RuntimeClient, case: Case, voice: str,
            output: Path, rng: random.Random, baseline: RuntimeClient | None,
            configured: RuntimeClient | None, baseline_configured: RuntimeClient | None,
            baseline_phase: int) -> dict:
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
    extra = {}
    if baseline:
        old, source["baseline"] = baseline.synthesize(**request)
        extra["baseline_phonemes"] = old["phonemes"]
        extra[f"poc{baseline_phase:02}_comparison"] = _comparison(
            source["baseline"], dotnet_wav, ("baseline", "dotnet"))
        if baseline_phase == 6:
            old_exact, source["baseline_exact"] = baseline.synthesize(**exact_request)
            if old_exact["phonemes"] != forced["phonemes"] or old_exact["pause_frames"] != forced["pause_frames"]:
                raise ValueError(f"Native replay inputs differed for {case.name}, {voice}.")
            extra["native_matched_inference"] = _comparison(
                source["baseline_exact"], exact_wav, ("baseline", "dotnet"))
    if configured:
        custom, source["configured"] = configured.synthesize(**request)
        extra["configured_phonemes"] = custom["phonemes"]
        extra["dictionary_comparison"] = _comparison(dotnet_wav, source["configured"], ("dotnet", "configured"))
        if baseline_configured:
            old, source["baseline_configured"] = baseline_configured.synthesize(**request)
            extra["baseline_configured_phonemes"] = old["phonemes"]
            extra["native_dictionary_comparison"] = _comparison(
                source["baseline_configured"], source["configured"], ("baseline", "dotnet"))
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
            "matched_inference": _comparison(python_wav, exact_wav), **extra}


def _blind_tracks(row: dict, baseline_phase: int) -> list[list[str]]:
    if baseline_phase == 6:
        pairs = (("poc06_comparison", "baseline", "dotnet"),
                 ("native_matched_inference", "baseline_exact", "exact"),
                 ("native_dictionary_comparison", "baseline_configured", "configured"))
        return [[a, b] for key, a, b in pairs if key in row and not row[key]["wav_identical"]]
    pair = ["baseline", "dotnet"] if "baseline" in row["files"] else ["python", "dotnet"]
    return [pair + (["configured"] if "configured" in row["files"] else [])]


def _page(records: list[dict], output: Path, *, blind: bool, baseline_phase: int) -> None:
    qualification = "baseline" in records[0]["files"]
    phase = baseline_phase + 1 if qualification else 5
    title = f"POC {phase:02} listening comparison"
    intro = ("Listen to the takes before opening the identified page. "
             "Compare pronunciation, timing, prosody, and expression."
             if blind else "The exact-input track feeds Python's phoneme chunks to the current .NET worker. "
                           "The other tracks take natural text as input.")
    rng = random.Random(505)
    parts = ["""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{TITLE}</title>
<style>
body { font: 1rem/1.5 system-ui, sans-serif; max-width: 62rem; margin: 2rem auto; padding: 0 1rem }
article { border-top: 1px solid #8886; padding: 1rem 0 }
h2 { font-size: 1.15rem }
.takes { display: grid; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr)); gap: 1rem }
audio { width: 100%; margin-top: .3rem }
pre { white-space: pre-wrap }
</style>
<h1>{TITLE}</h1>""".replace("{TITLE}", title), f"<p>{intro}</p>"]
    link = "index.html" if blind else "blind.html"
    parts.append(f'<p><a href="{link}">{"Identified comparison" if blind else "Blind comparison"}</a></p>')
    if blind and baseline_phase == 6 and not any(_blind_tracks(row, 6) for row in records):
        parts.append("<p>All matched POC 06 and POC 07 WAVs are byte-identical. "
                     "Use the identified page to review the candidate and the Python reference.</p>")
    for row in records:
        groups = _blind_tracks(row, baseline_phase) if blind else [list(row["files"])]
        if not groups:
            continue
        title = html.escape(f"{row['label']} — {row['voice']}")
        text = html.escape(" ".join(part["text"] for part in row["segments"]))
        parts.append(f'<article><h2>{title}</h2><p>{text}</p>')
        versions = {"python": "Python FP32", "dotnet": f"POC {phase:02} candidate" if qualification else ".NET FP32",
                    "exact": f"POC {phase:02} with Python phonemes", "baseline": f"POC {baseline_phase:02} native",
                    "configured": f"POC {phase:02} with example dictionary",
                    "baseline_exact": "POC 06 with Python phonemes", "baseline_configured": "POC 06 with example dictionary"}
        for engines in groups:
            if blind:
                rng.shuffle(engines)
            parts.append('<div class="takes">')
            for index, engine in enumerate(engines):
                label = f"Take {'ABC'[index]}" if blind else versions[engine]
                waveform = row["files"][engine]
                parts.append(f'<div>{label}<br><audio controls preload="none" src="{waveform}"></audio></div>')
            parts.append("</div>")
        if not blind:
            phones = [f"{versions[engine]}: " + "\n".join(" | ".join(part) for part in row[key])
                      for engine in row["files"] if (key := f"{engine}_phonemes") in row]
            parts.append("<details><summary>Phoneme chunks</summary><pre>" +
                         html.escape("\n".join(phones)) + "</pre></details>")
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
            blind_tracks = {track for group in _blind_tracks(row, records.get("baseline_phase", 5))
                            for track in group}
            if name not in pages[0] or (name in pages[1]) != (engine in blind_tracks):
                raise ValueError(f"Unexpected playback references for {name}.")
    return len(inventory)


def generate(python_bundle: Path, dotnet_bundle: Path, output: Path, cpu: str,
             baseline_bundle: Path | None, dictionary: Path | None, baseline_phase: int) -> None:
    """Render a fixed cohort with the prioritized voices and document the comparison."""
    (output / "wav").mkdir(parents=True, exist_ok=True)
    if any((output / "wav").iterdir()):
        raise ValueError("Choose a fresh output directory for the listening corpus.")
    rng = random.Random(27105)
    arguments = () if cpu == "default" else ("--cpu-profile", cpu)
    records = []
    with ExitStack() as stack:
        def launch(bundle: Path, options: tuple[str, ...] = arguments) -> RuntimeClient:
            client = stack.enter_context(RuntimeClient(bundle, arguments=options))
            client.expect("starting")
            client.expect("ready")
            return client

        reference = launch(python_bundle)
        candidate = launch(dotnet_bundle)
        baseline = launch(baseline_bundle) if baseline_bundle else None
        configured_args = (*arguments, "--pronunciation-dictionary", str(dictionary.resolve())) if dictionary else None
        configured = launch(dotnet_bundle, configured_args) if configured_args else None
        baseline_configured = (launch(baseline_bundle, configured_args)
                               if baseline_bundle and configured_args and baseline_phase == 6 else None)
        cases = _cases()
        if baseline or configured:
            text = "Nguyen from Worcester announced the 21st result. Attendance increased by 12.5%."
            cases.append(Case("linguistics", "application-dictionary", "Names and statistics",
                              "Application dictionary", text, (SpeechSegment(text),), ExpressionProfile(),
                              "Custom Kokoro phonemes", "Compare names in context."))
        if baseline_phase == 6:
            cases.extend([TEXT_CASES[8], TEXT_CASES[9]])
        for case in cases:
            voices = VOICES if baseline or case.group in {"profiles", "pronunciation", "dynamic-pacing"} else VOICES[:2]
            for voice in voices:
                override = case.name in OVERRIDE_PROBES
                records.append(_render(reference, candidate, case, voice, output, rng, baseline,
                                       configured if override else None,
                                       baseline_configured if override else None, baseline_phase))
            print(f"Rendered {case.name}.", flush=True)
        reference.shutdown()
        candidate.shutdown()
        if baseline:
            baseline.shutdown()
        if configured:
            configured.shutdown()
        if baseline_configured:
            baseline_configured.shutdown()
    payload = {"cpu_profile": cpu, "sample_rate": 24000, "baseline_phase": baseline_phase, "samples": records}
    (output / "comparisons.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
    _page(records, output / "index.html", blind=False, baseline_phase=baseline_phase)
    _page(records, output / "blind.html", blind=True, baseline_phase=baseline_phase)


def verify_controls(bundle: Path, output: Path, cpu: str) -> None:
    """Measure rate and check exact pause and fade frames in four voices."""
    measurements = {}
    with RuntimeClient(bundle, arguments=("--cpu-profile", cpu)) as client:
        client.expect("starting")
        client.expect("ready")
        for voice in VOICES:
            rate_cases = (TEXT_CASES[8], TEXT_CASES[0], TEXT_CASES[9])
            durations = {str(case.profile.speed): _validate_wav(client.synthesize(
                **case_request(case, voice))[1]) for case in rate_cases}
            slow, normal, fast = durations.values()
            if not slow > normal > fast:
                raise ValueError(f"Expected ordered rate durations for {voice}.")

            plain, wav = client.synthesize(**case_request(DYNAMIC[3], voice))
            faded, faded_wav = client.synthesize(**case_request(DYNAMIC[4], voice))
            samples, with_fades = _pcm(wav), _pcm(faded_wav)
            if (plain["pause_frames"] != [0, 0, 14_400] or faded["pause_frames"] != plain["pause_frames"]
                    or faded["segment_frames"] != plain["segment_frames"] or samples.size != with_fades.size):
                raise ValueError(f"Pause or fade changed frame accounting for {voice}.")
            start = 0
            for index, frames in enumerate(plain["segment_frames"]):
                end = start + frames
                first = start + (120 if index > 0 else 0)
                last = end - (120 if index < 3 else 0)
                if not np.array_equal(samples[first:last], with_fades[first:last]):
                    raise ValueError(f"Fade changed samples outside the 5 ms join for {voice}.")
                if index < 3:
                    pause = plain["pause_frames"][index]
                    if (with_fades[end - 1] or with_fades[end + pause] or
                            np.any(samples[end:end + pause]) or np.any(with_fades[end:end + pause])):
                        raise ValueError(f"Expected zero at the faded join and during the pause for {voice}.")
                    start = end + pause
            measurements[voice] = {"rate_durations_seconds": durations, "pause_frames": plain["pause_frames"],
                                   "fade_frames": 120, "fade_duration_seconds": _validate_wav(faded_wav)}
        client.shutdown()
    output.mkdir(parents=True, exist_ok=True)
    path = output / "controls.json"
    path.write_text(json.dumps(measurements, indent=2) + "\n", encoding="utf-8")
    print(f"Verified rate, pause and fade behavior for {len(measurements)} voices. {path}")


def main() -> int:
    """Generate or verify the local POC 05 comparisons."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("samples", "verify", "controls"))
    parser.add_argument("--python-bundle", type=Path, default=PYTHON_BUNDLE)
    parser.add_argument("--dotnet-bundle", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--baseline-dotnet-bundle", type=Path)
    parser.add_argument("--baseline-phase", type=int, choices=(5, 6), default=5,
                        help="Label the baseline and compare exact and configured audio in POC 07.")
    parser.add_argument("--pronunciation-dictionary", type=Path)
    parser.add_argument("--output", type=Path, default=RECORDINGS)
    parser.add_argument("--cpu-profile", choices=("default", "balanced", "low-impact", "performance"),
                        default="balanced")
    args = parser.parse_args()
    if args.mode == "controls":
        verify_controls(args.dotnet_bundle, args.output, args.cpu_profile)
        return 0
    if args.mode == "samples":
        if args.baseline_phase == 6 and not args.baseline_dotnet_bundle:
            parser.error("--baseline-phase 6 requires --baseline-dotnet-bundle.")
        generate(args.python_bundle, args.dotnet_bundle, args.output, args.cpu_profile,
                 args.baseline_dotnet_bundle, args.pronunciation_dictionary, args.baseline_phase)
    print(f"Verified {verify(args.output)} WAVs and both comparison pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
