# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Compare standalone WAV and phoneme output against the verified POC 02 corpus."""

import argparse
import json
import wave
from collections import Counter
from html import escape
from pathlib import Path
from shutil import copyfile

import numpy as np

from .build_runtime import DEFAULT_OUTPUT
from .evaluate_expression import SAMPLES_DIR
from .expression_cases import DIAGNOSTICS, PRIMARY, Case
from .expression_review import _PageAudio, inspect_wav, verify_package
from .runtime_client import RuntimeClient, case_request

DEFAULT_REVIEW = Path("output/audio/poc-03")
VOICES = ("am_michael", "bm_george", "bf_emma", "af_heart")
REPEAT = {"neutral", "override", "combined"}


def _pcm(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wav:
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.int32)


def _render_sample(
    client: RuntimeClient, output: Path, source: Path, reference: dict, case: Case,
) -> dict:
    rel = Path(reference["path"])
    direct, runtime = output / "reference" / rel, output / "runtime" / rel
    for path in (direct, runtime):
        path.parent.mkdir(parents=True, exist_ok=True)
    copyfile(source / rel, direct)
    fields = case_request(case, reference["voice"], phonemes=True)
    result, audio = client.synthesize(**fields)
    runtime.write_bytes(audio)
    wav = inspect_wav(runtime, result["segment_frames"], result["pause_frames"])
    identical = wav["pcm_sha256"] == reference["pcm_sha256"]
    difference = None
    if wav["audio_frames"] == reference["audio_frames"]:
        delta = _pcm(runtime) - _pcm(direct) if not identical else np.zeros(1, dtype=np.int32)
        difference = {
            "differing_pcm_frames": int(np.count_nonzero(delta)),
            "max_pcm_difference": int(np.max(np.abs(delta))),
            "rms_pcm_difference": float(np.sqrt(np.mean(delta.astype(np.float64) ** 2))),
        }
    repeat = None
    if case.name in REPEAT:
        second, second_audio = client.synthesize(**fields)
        repeat = audio == second_audio and second["phonemes"] == result["phonemes"]
    return {
        "id": reference["id"],
        "group": case.group,
        "case": case.name,
        "label": case.label,
        "requested": fields,
        "reference_path": direct.relative_to(output).as_posix(),
        "runtime_path": runtime.relative_to(output).as_posix(),
        "reference_duration_seconds": reference["audio_seconds"],
        "runtime_duration_seconds": wav["audio_seconds"],
        "reference_rail_frames": reference["rail_frames"],
        "runtime_rail_frames": wav["rail_frames"],
        "pcm_identical": identical,
        "wav_identical": direct.read_bytes() == audio,
        "reference_pcm_sha256": reference["pcm_sha256"],
        "runtime_pcm_sha256": wav["pcm_sha256"],
        "pcm_difference": difference,
        "phonemes_identical": result["phonemes"] == reference["phoneme_chunks_per_segment"],
        "reference_phonemes": reference["phoneme_chunks_per_segment"],
        "runtime_phonemes": result["phonemes"],
        "segment_frames_identical": result["segment_frames"] == reference["segment_frames"],
        "pause_frames_identical": result["pause_frames"] == reference["inserted_pause_frames"],
        "reference_segment_frames": reference["segment_frames"],
        "reference_pause_frames": reference["inserted_pause_frames"],
        "segment_frames": result["segment_frames"],
        "pause_frames": result["pause_frames"],
        "voice_matches": result["voice"] == reference["voice"],
        "repeat_identical": repeat,
    }


def _write_page(output: Path, samples: list[dict]) -> None:
    sections = []
    for case in PRIMARY + DIAGNOSTICS:
        rows = []
        for sample in samples:
            if (sample["group"], sample["case"]) != (case.group, case.name):
                continue
            voice = escape(sample["requested"]["voice"])
            players = "".join(
                f'<td><audio controls preload="none" src="{escape(sample[f"{kind}_path"])}" '
                f'aria-label="{voice}, {kind}"></audio>'
                f'<span>{sample[f"{kind}_duration_seconds"]:.3f} s</span></td>'
                for kind in ("reference", "runtime")
            )
            match = "PCM matches" if sample["pcm_identical"] else "PCM differs"
            rows.append(f"<tr><th scope='row'>{voice}</th>{players}<td>{match}</td></tr>")
        sections.append(
            f'<details{" open" if case.group == "profiles" else ""}>'
            f'<summary>{escape(case.label)}</summary><p>{escape(case.original)}</p>'
            '<div class="scroll"><table><thead><tr><th>Voice</th><th>POC 02 reference</th>'
            '<th>Standalone runtime</th><th>Waveform</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div></details>'
        )
    (output / "index.html").write_text(f"""<!doctype html>
<!-- Copyright 2027 PowerCommands -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Standalone Runtime Listening Comparison</title>
<style>
body {{ font: 16px/1.5 system-ui, sans-serif; color: #172528; background: #f5f6f3; margin: 0 }}
header {{ color: white; background: #142a2a; padding: 1.5rem max(1rem, calc((100% - 65rem)/2)) }}
h1 {{ margin: .25rem 0; font-size: clamp(1.7rem, 5vw, 2.8rem) }}
main {{ max-width: 65rem; margin: auto; padding: 1rem }}
details {{ background: white; border: 1px solid #d5ded7; border-radius: .6rem; padding: 1rem;
           margin-bottom: .7rem }}
summary {{ color: #155950; cursor: pointer; font-weight: 650 }}
.scroll {{ overflow-x: auto }}
table {{ border-collapse: collapse; width: 100%; text-align: left }}
th, td {{ border-bottom: 1px solid #d5ded7; padding: .5rem; vertical-align: middle }}
audio {{ width: 100%; min-width: 12rem }}
td span {{ display: block; font-size: .88rem; color: #3c5550 }}
a {{ color: #155950 }}
</style></head>
<body><header><p>The Commentary Lab · POC 03</p><h1>Standalone Runtime Listening Comparison</h1></header>
<main><p>Play each pair at a consistent volume. Listen for changes in voice, pronunciation,
speed, and transitions. Use the durations and waveform results to locate differences.</p>
<p><a href="guide.json">Synthesis settings and measurements (JSON)</a></p>
{"".join(sections)}</main></body></html>
""", encoding="utf-8")


def verify(output: Path) -> int:
    """Verify paired audio, page sources, hashes, voice, pauses and phoneme diagnostics."""
    guide = json.loads((output / "guide.json").read_text(encoding="utf-8"))
    samples = guide["samples"]
    expected = Counter((case.group, case.name, voice)
                       for case in PRIMARY + DIAGNOSTICS for voice in VOICES)
    if Counter((s["group"], s["case"], s["requested"]["voice"]) for s in samples) != expected:
        raise ValueError("The reference and runtime listening grid is incomplete.")
    sources = _PageAudio()
    sources.feed((output / "index.html").read_text(encoding="utf-8"))
    if Counter(sources.paths) != Counter(s[k] for s in samples
                                         for k in ("reference_path", "runtime_path")):
        raise ValueError("The page audio sources differ from the guide.")
    for sample in samples:
        if not (sample["phonemes_identical"] and sample["voice_matches"]
                and sample["pause_frames_identical"]):
            raise ValueError(f"Synthesis controls differ in {sample['id']}.")
        if sample["case"] in REPEAT and sample["repeat_identical"] is not True:
            raise ValueError(f"Repeated synthesis differs in {sample['id']}.")
        direct_path = output / sample["reference_path"]
        runtime_path = output / sample["runtime_path"]
        direct = inspect_wav(direct_path, sample["reference_segment_frames"],
                             sample["reference_pause_frames"])
        runtime = inspect_wav(runtime_path, sample["segment_frames"], sample["pause_frames"])
        if (
            direct["pcm_sha256"] != sample["reference_pcm_sha256"]
            or runtime["pcm_sha256"] != sample["runtime_pcm_sha256"]
            or sample["pcm_identical"] != (direct["pcm_sha256"] == runtime["pcm_sha256"])
            or sample["wav_identical"] != (direct_path.read_bytes() == runtime_path.read_bytes())
        ):
            raise ValueError(f"Paired WAVs differ from the guide for {sample['id']}.")
    return len(samples)


def generate(bundle: Path, source: Path, output: Path) -> None:
    """Re-run the complete expression corpus through a single packaged session."""
    verify_package(source)
    guide = json.loads((source / "guide.json").read_text(encoding="utf-8"))
    references = {(sample["group"], sample["condition"], sample["voice"]): sample
                  for sample in guide["samples"]}
    results = []
    with RuntimeClient(bundle) as client:
        client.expect("starting")
        client.expect("ready")
        for voice in VOICES:
            for case in PRIMARY + DIAGNOSTICS:
                reference = references[case.group, case.name, voice]
                results.append(_render_sample(client, output, source, reference, case))
            print(f"Compared {len(PRIMARY) + len(DIAGNOSTICS)} WAV pairs for {voice}.", flush=True)
        client.shutdown()
    (output / "guide.json").write_text(
        json.dumps({"samples": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _write_page(output, results)


def main() -> int:
    """Generate or verify the paired listening package."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("samples", "verify"))
    parser.add_argument("--bundle", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--reference", type=Path, default=SAMPLES_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_REVIEW)
    args = parser.parse_args()
    if args.mode == "samples":
        generate(args.bundle, args.reference, args.output)
    print(f"Verified {verify(args.output)} matched WAV pairs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
