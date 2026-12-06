# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Offline checks for long input, local voices, and WAV handling."""

import io
import tempfile
import unittest
import wave
from collections.abc import Iterator
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from commentary_lab.kokoro import (
    MAX_CHUNK,
    KokoroError,
    list_voices,
    split_phonemes,
    write_pcm_wav,
    write_wav,
)


class KokoroTests(unittest.TestCase):
    """Exercise the local file and chunking logic without model weights."""

    def test_long_text_keeps_order_and_prefers_sentence_end(self) -> None:
        """Retain all phones and keep the original sentence boundary."""
        first = ("a " * 120).strip() + "."
        second = ("b " * 120).strip() + "!"
        chunks = list(split_phonemes(f"{first} {second}"))
        self.assertEqual(chunks, [first, second])
        self.assertTrue(all(len(chunk) <= MAX_CHUNK for chunk in chunks))

    def test_long_sentence_splits_at_a_space(self) -> None:
        """Preserve all words when a sentence has no punctuation."""
        phones = " ".join(["wɜɹd"] * MAX_CHUNK)
        chunks = list(split_phonemes(phones))
        self.assertGreater(len(chunks), 1)
        self.assertEqual(" ".join(chunks), phones)
        self.assertTrue(all(len(chunk) <= MAX_CHUNK for chunk in chunks))

    def test_unbroken_input_cannot_overflow_context(self) -> None:
        """Explain when there is no safe boundary for a single long word."""
        with self.assertRaisesRegex(ValueError, "single phoneme sequence"):
            list(split_phonemes("a" * (MAX_CHUNK + 1)))

    def test_voice_listing_filters_to_english_files(self) -> None:
        """Expose the installed American and British voice identifiers."""
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory)
            voices = model / "voices"
            voices.mkdir()
            for name in ("bm_george.bin", "af_heart.bin", "af.bin", "jf_alpha.bin"):
                (voices / name).touch()
            self.assertEqual(list_voices(model), ["af_heart", "bm_george"])

    def test_wav_preserves_native_rate_and_sample_order(self) -> None:
        """Write a single mono WAV from consecutive inference chunks."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.wav"
            chunks = iter([
                np.array([0, 0.5], dtype="float32"), np.array([-0.5], dtype="float32")
            ])
            self.assertEqual(write_wav(path, chunks), 3 / 24_000)
            with wave.open(str(path), "rb") as wav:
                fmt = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
                self.assertEqual(fmt, (1, 2, 24_000))
                values = np.frombuffer(wav.readframes(3), dtype="<i2")
                self.assertEqual(values.tolist(), [0, 16384, -16384])

    def test_wav_failure_preserves_existing_file(self) -> None:
        """Leave the previous WAV intact after an error in a later chunk."""
        def failed_inference() -> Iterator[NDArray[np.float32]]:
            yield np.array([0.5], dtype="float32")
            raise KokoroError("inference stopped")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.wav"
            path.write_bytes(b"previous data")
            with self.assertRaisesRegex(KokoroError, "inference stopped"):
                write_wav(path, failed_inference())
            self.assertEqual(path.read_bytes(), b"previous data")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_pcm_scaling_does_not_change_input_and_clips_at_native_rails(self) -> None:
        source = np.array([-.5, -2, 0, 2, .5], dtype=np.float32)[::-1]
        original = source.copy()
        with io.BytesIO() as data:
            self.assertEqual(write_pcm_wav(data, iter((source,))), source.size / 24_000)
            data.seek(0)
            with wave.open(data, "rb") as wav:
                pcm = np.frombuffer(wav.readframes(source.size), dtype="<i2")
        self.assertEqual(pcm.tolist(), [16384, 32767, 0, -32768, -16384])
        np.testing.assert_array_equal(source, original)
