# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Configure delivery and assemble local Kokoro speech at its native rate."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from numbers import Real
from types import MappingProxyType
from typing import TYPE_CHECKING

from .kokoro import MAX_SPEED, MIN_SPEED, SAMPLE_RATE, KokoroError

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray


def _validate_speed(speed: float) -> None:
    if (
        isinstance(speed, bool)
        or not isinstance(speed, Real)
        or not MIN_SPEED <= speed <= MAX_SPEED
    ):
        raise ValueError(f"Speech speed must be between {MIN_SPEED} and {MAX_SPEED}.")


def _validate_milliseconds(name: str, value: int, maximum: int) -> None:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{name} must be a whole number from 0 to {maximum} ms.")


def _frames(milliseconds: int) -> int:
    return milliseconds * SAMPLE_RATE // 1000


@dataclass(frozen=True)
class SpeechSegment:
    """Supply one synthesis call, an optional speed override, and a following pause."""

    text: str
    speed: float | None = None
    pause_after_ms: int = 0

    def __post_init__(self) -> None:
        """Validate segment settings before synthesis."""
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("A speech segment must have non-empty text.")
        if self.speed is not None:
            _validate_speed(self.speed)
        _validate_milliseconds("Segment pause", self.pause_after_ms, 10_000)


@dataclass(frozen=True)
class ExpressionProfile:
    """Set a default rate and optional fade at joins between explicit segments."""

    speed: float = 1.0
    fade_ms: int = 0

    def __post_init__(self) -> None:
        """Validate the profile's playback controls."""
        _validate_speed(self.speed)
        _validate_milliseconds("Join fade", self.fade_ms, 100)


# These are experimental delivery presets. Text, voice, and boundaries are supplied
# by the caller. Kokoro receives the ordinary text, voice, and speed arguments.
PROFILES = MappingProxyType({
    "neutral": ExpressionProfile(),
    "conversational": ExpressionProfile(0.98),
    "excited": ExpressionProfile(1.05),
    "dramatic": ExpressionProfile(0.94, fade_ms=5),
    "urgent": ExpressionProfile(1.09, fade_ms=5),
    "disappointed": ExpressionProfile(0.95),
    "analytical": ExpressionProfile(0.98),
})


@dataclass(frozen=True)
class RenderedSpeech:
    """Hold the assembled mono waveform and its speech and inserted pause lengths."""

    samples: NDArray[np.float32]
    segment_frames: tuple[int, ...]
    pause_frames: tuple[int, ...]


def render_expression(
    synthesize: Callable[[str, str, float], Iterable[NDArray[np.float32]]],
    text: str | Sequence[SpeechSegment],
    *,
    voice: str,
    profile: str | ExpressionProfile = "neutral",
) -> RenderedSpeech:
    """Synthesize each segment with one voice and join it with optional fades and silence."""
    import numpy as np

    if isinstance(profile, str):
        if profile not in PROFILES:
            names = ", ".join(PROFILES)
            raise ValueError(f"Unknown expression profile {profile!r}. Choose from {names}.")
        profile = PROFILES[profile]
    if not isinstance(profile, ExpressionProfile):
        raise ValueError("Profile must be a name or an ExpressionProfile.")
    if not isinstance(voice, str) or not voice.strip():
        raise ValueError("Provide a voice identifier for the passage.")
    if isinstance(text, str):
        segments = (SpeechSegment(text),)
    elif isinstance(text, Sequence) and text and all(isinstance(part, SpeechSegment) for part in text):
        segments = tuple(text)
    else:
        raise ValueError("Provide text or a non-empty sequence of SpeechSegment values.")
    if segments[-1].pause_after_ms:
        raise ValueError("A segment pause must precede another speech segment.")

    pieces = []
    segment_frames = []
    pauses = tuple(_frames(part.pause_after_ms) for part in segments[:-1])
    fade_frames = _frames(profile.fade_ms)
    for index, part in enumerate(segments):
        speed = profile.speed if part.speed is None else part.speed
        chunks = []
        for chunk in synthesize(part.text, voice, speed):
            if chunk.ndim != 1 or not chunk.size or not np.isfinite(chunk).all():
                raise KokoroError("Expected finite, non-empty mono audio from synthesis.")
            chunks.append(chunk)
        if not chunks:
            raise KokoroError("Synthesis returned no frames for a speech segment.")
        speech = chunks[0] if len(chunks) == 1 else np.concatenate(chunks)
        segment_frames.append(speech.size)

        edge = min(fade_frames, speech.size // 2)
        if edge and len(segments) > 1:
            speech = speech.copy()
            ramp = np.linspace(0, 1, edge, dtype=np.float32)
            if index:
                speech[:edge] *= ramp
            if index < len(pauses):
                speech[-edge:] *= ramp[::-1]
        pieces.append(speech)
        if index < len(pauses) and pauses[index]:
            pieces.append(np.zeros(pauses[index], dtype=speech.dtype))

    samples = pieces[0] if len(pieces) == 1 else np.concatenate(pieces)
    return RenderedSpeech(samples, tuple(segment_frames), pauses)
