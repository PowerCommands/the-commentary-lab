# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Validate standalone synthesis requests and render them on one persistent engine."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from io import BytesIO
from threading import Event
from time import perf_counter
from typing import TYPE_CHECKING

from .expression import PROFILES, ExpressionProfile, SpeechSegment, render_expression
from .kokoro import SAMPLE_RATE, Kokoro, write_pcm_wav

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

MAX_SEGMENTS = 32
MAX_TEXT = 4_000


class Cancelled(Exception):
    """A request was cancelled before its result was published."""


@dataclass(frozen=True)
class SynthesisRequest:
    """Hold validated delivery settings and optionally request phoneme diagnostics."""

    voice: str
    segments: tuple[SpeechSegment, ...]
    profile: ExpressionProfile
    include_phonemes: bool

    @classmethod
    def parse(cls, fields: dict, voices: list[str]) -> SynthesisRequest:
        """Validate protocol fields and apply the named preset and rate overrides."""
        allowed = {"voice", "text", "segments", "profile", "speed", "fade_ms",
                   "include_phonemes"}
        if fields.keys() - allowed:
            raise ValueError("Synthesis request contains unsupported fields.")
        voice = fields.get("voice")
        if voice not in voices:
            raise ValueError("Select an installed voice from the voices response.")
        name = fields.get("profile", "neutral")
        if not isinstance(name, str) or name not in PROFILES:
            raise ValueError("Select a supported expression profile.")
        preset = PROFILES[name]
        profile = ExpressionProfile(
            speed=fields.get("speed", preset.speed), fade_ms=fields.get("fade_ms", preset.fade_ms)
        )
        if ("text" in fields) == ("segments" in fields):
            raise ValueError("Provide either text or segments.")
        raw_segments = fields.get("segments", [{"text": fields.get("text")}])
        if not isinstance(raw_segments, list) or not 1 <= len(raw_segments) <= MAX_SEGMENTS:
            raise ValueError(f"Provide between 1 and {MAX_SEGMENTS} segments.")
        segments = []
        for part in raw_segments:
            if not isinstance(part, dict) or part.keys() - {"text", "speed", "pause_after_ms"}:
                raise ValueError("Each segment supports text, speed and pause_after_ms.")
            segments.append(SpeechSegment(
                part.get("text"), part.get("speed"), part.get("pause_after_ms", 0)
            ))
        if segments[-1].pause_after_ms:
            raise ValueError("A segment pause must precede another speech segment.")
        if sum(len(part.text) for part in segments) > MAX_TEXT:
            raise ValueError(f"Request text must contain at most {MAX_TEXT} characters.")
        for part in segments:
            try:
                part.text.encode("utf-8")
            except UnicodeEncodeError as error:
                raise ValueError("Text must contain valid Unicode characters.") from error
        include_phonemes = fields.get("include_phonemes", False)
        if type(include_phonemes) is not bool:
            raise ValueError("include_phonemes must be true or false.")
        return cls(voice, tuple(segments), profile, include_phonemes)


@dataclass(frozen=True)
class SynthesisResult:
    """Hold one complete WAV and its timing and assembly metadata."""

    wav: bytes
    metadata: dict


def synthesize(
    engine: Kokoro, request: SynthesisRequest, cancelled: Event
) -> SynthesisResult:
    """Render one complete request while checking cancellation at inference boundaries."""
    started = perf_counter()
    first_waveform = None
    inference_chunks = 0

    def chunks(text: str, voice: str, speed: float) -> Iterator[NDArray[np.float32]]:
        nonlocal first_waveform, inference_chunks
        if cancelled.is_set():
            raise Cancelled
        for waveform in engine.synthesize(text, voice, speed):
            if cancelled.is_set():
                raise Cancelled
            if first_waveform is None:
                first_waveform = perf_counter() - started
            inference_chunks += 1
            yield waveform
            if cancelled.is_set():
                raise Cancelled

    rendered = render_expression(chunks, request.segments, voice=request.voice,
                                 profile=request.profile)
    render_seconds = perf_counter() - started
    if cancelled.is_set():
        raise Cancelled
    with BytesIO() as target:
        audio_seconds = write_pcm_wav(target, iter((rendered.samples,)))
        wav = target.getvalue()
    metadata = {
        "voice": request.voice,
        "sample_rate": SAMPLE_RATE,
        "channels": 1,
        "sample_width": 2,
        "audio_seconds": audio_seconds,
        "segment_frames": rendered.segment_frames,
        "pause_frames": rendered.pause_frames,
        "first_waveform_seconds": first_waveform,
        "render_seconds": render_seconds,
        "wav_ready_seconds": perf_counter() - started,
        "inference_chunks": inference_chunks,
    }
    if request.include_phonemes:
        metadata["phonemes"] = [
            engine.phonemize(part.text, request.voice) for part in request.segments
        ]
    return SynthesisResult(wav, metadata)
