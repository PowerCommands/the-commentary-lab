# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Exercise expression rendering and the listening package without model assets."""

import io
import tempfile
import unittest
import wave
from collections.abc import Iterator
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np
from numpy.typing import NDArray

from commentary_lab.expression import PROFILES, ExpressionProfile, SpeechSegment, render_expression
from commentary_lab.kokoro import SAMPLE_RATE, KokoroError, write_wav
from scripts.evaluate_expression import generate_samples
from scripts.expression_review import inspect_wav, verify_package


class _Engine:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, float]] = []
        self.samples = np.full(64, 0.25, dtype=np.float32)

    def synthesize(self, text: str, voice: str, speed: float) -> Iterator[NDArray[np.float32]]:
        self.calls.append((text, voice, speed))
        yield self.samples[:32]
        yield self.samples[32:]

    def phonemize(self, text: str, voice: str) -> list[str]:
        return [text]


class ExpressionTests(unittest.TestCase):
    """Verify delivery settings and lossless timing across segment joins."""

    def test_named_preset_and_segment_override_are_deterministic(self) -> None:
        """Use one selected voice and let each segment override the preset rate."""
        engine = _Engine()
        parts = (SpeechSegment("Ready?", pause_after_ms=10), SpeechSegment("Go!", speed=2.0))
        result = render_expression(engine.synthesize, parts, voice="bm_george", profile="urgent")
        repeated = render_expression(
            engine.synthesize, parts, voice="bm_george", profile=PROFILES["urgent"],
        )
        self.assertEqual(engine.calls, [("Ready?", "bm_george", 1.09), ("Go!", "bm_george", 2.0)] * 2)
        np.testing.assert_array_equal(result.samples, repeated.samples)
        self.assertEqual(result.segment_frames, (64, 64))
        self.assertEqual(result.pause_frames, (240,))

    def test_assembly_fades_only_joins_without_changing_duration(self) -> None:
        """Write native mono audio with exact silence and zero-valued faded joins."""
        engine = _Engine()
        parts = (SpeechSegment("First.", pause_after_ms=150), SpeechSegment("Second."))
        result = render_expression(
            engine.synthesize, parts, voice="af_heart", profile=ExpressionProfile(0.5, 1),
        )
        np.testing.assert_array_equal(engine.samples, np.full(64, 0.25))
        np.testing.assert_array_equal(result.samples[[0, 63, 3664, -1]], [0.25, 0, 0, 0.25])
        self.assertFalse(result.samples[64:3664].any())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "assembled.wav"
            duration = write_wav(path, iter((result.samples,)))
            self.assertEqual(duration, (128 + 3600) / SAMPLE_RATE)
            with wave.open(str(path), "rb") as wav:
                self.assertEqual((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()),
                                 (SAMPLE_RATE, 1, 2))
            properties = inspect_wav(path, result.segment_frames, result.pause_frames)
            self.assertEqual(properties["join_jumps_pcm16"], [0])
            with self.assertRaisesRegex(ValueError, "silent frames"):
                inspect_wav(path, (62, 66), result.pause_frames)

    def test_no_fade_preserves_input_samples_at_each_boundary(self) -> None:
        """Preserve the waveform exactly when concatenating at zero added pause."""
        engine = _Engine()
        parts = [SpeechSegment("First."), SpeechSegment("Second.")]
        result = render_expression(engine.synthesize, parts, voice="af_heart")
        np.testing.assert_array_equal(result.samples, np.tile(engine.samples, 2))
        self.assertEqual(result.pause_frames, (0,))

    def test_configuration_rejects_bad_values_before_inference(self) -> None:
        """Reject invalid rates, pause/fade values, and malformed render requests."""
        for value in (0.49, 2.01, float("nan"), float("inf"), True, "1.0", None):
            with self.subTest(speed=value), self.assertRaisesRegex(ValueError, "Speech speed"):
                ExpressionProfile(speed=value)
        with self.assertRaisesRegex(ValueError, "Speech speed"):
            SpeechSegment("Text", speed=2.01)
        with self.assertRaisesRegex(ValueError, "non-empty text"):
            SpeechSegment("  ")
        with self.assertRaisesRegex(ValueError, "Segment pause"):
            SpeechSegment("Text", pause_after_ms=-1)
        with self.assertRaisesRegex(ValueError, "Join fade"):
            ExpressionProfile(fade_ms=2.5)

        engine = _Engine()
        cases = (
            ("Text", "af_heart", "unknown", "Unknown expression profile"),
            ("Text", "af_heart", object(), "Profile must"),
            ("Text", "  ", "neutral", "voice identifier"),
            ([], "af_heart", "neutral", "non-empty sequence"),
            (None, "af_heart", "neutral", "non-empty sequence"),
            ((SpeechSegment("Text", pause_after_ms=1),), "af_heart", "neutral", "another speech segment"),
        )
        for text, voice, profile, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                render_expression(engine.synthesize, text, voice=voice, profile=profile)
        self.assertEqual(engine.calls, [])

    def test_synthesis_rejects_invalid_audio(self) -> None:
        """Reject a missing chunk or a waveform the WAV writer cannot use."""
        for chunks in ([], [np.array([np.nan])], [np.zeros((2, 1))], [np.array([])]):
            with self.subTest(chunks=chunks), self.assertRaises(KokoroError):
                render_expression(lambda *_: chunks, "Text", voice="af_heart")


class ReviewTests(unittest.TestCase):
    """Check that the offline generator creates every take and usable relative links."""

    def test_review_round_trip_and_broken_source(self) -> None:
        """Verify the complete package, then detect a changed audio reference."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            with patch("socket.socket", side_effect=AssertionError("Unexpected socket")), redirect_stdout(io.StringIO()):
                generate_samples(_Engine(), output)
                self.assertEqual(verify_package(output), (28, 76))
            page = output / "index.html"
            html = page.read_text(encoding="utf-8")
            page.write_text(
                html.replace('src="profiles/', 'src="missing/', 1), encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "audio sources differ"):
                verify_package(output)
