# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Local English Kokoro-82M inference and native-rate WAV export."""

from __future__ import annotations

import json
import logging
import re
import wave
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING, BinaryIO

if TYPE_CHECKING:
    import numpy as np
    import onnxruntime as ort
    from numpy.typing import NDArray

DEFAULT_MODEL_DIR = Path("models/kokoro-v1.0")
DEFAULT_VOICE = "af_heart"
SAMPLE_RATE = 24_000
MIN_SPEED = 0.5
MAX_SPEED = 2.0
MAX_CHUNK = 400
THREADS = 4
_VOICE_ROWS = 510
_STYLE_WIDTH = 256
PROVIDERS = {"cpu": "CPUExecutionProvider", "gpu": "CUDAExecutionProvider"}
_ENGLISH_VOICE = re.compile(r"[ab][fm]_[a-z]+")
_SENTENCE_END = re.compile(r"[.!?…][\"”)]*(?=\s)")
_UNKNOWN = "❓"
logger = logging.getLogger(__name__)

GRAPH_LEVELS = ("disabled", "basic", "extended", "all")
MODEL_NAME = re.compile(r"model(?:_[a-z0-9]+)?\.onnx")


@dataclass(frozen=True)
class CpuExecution:
    """Configure ONNX Runtime's per-session CPU scheduling and graph passes."""

    intra_threads: int = THREADS
    inter_threads: int = 0
    parallel: bool = False
    graph: str = "all"
    spin: bool = True

    def __post_init__(self) -> None:
        if self.intra_threads < 1 or self.inter_threads < 0:
            raise ValueError("Intra-operation threads must be positive and inter-operation threads nonnegative.")
        if self.graph not in GRAPH_LEVELS:
            raise ValueError(f"Unknown graph optimization level {self.graph!r}.")

    def session_options(self) -> ort.SessionOptions:
        """Create native options when the provider is instantiated."""
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = self.intra_threads
        options.inter_op_num_threads = self.inter_threads
        options.execution_mode = (
            ort.ExecutionMode.ORT_PARALLEL if self.parallel else ort.ExecutionMode.ORT_SEQUENTIAL
        )
        options.graph_optimization_level = {
            "disabled": ort.GraphOptimizationLevel.ORT_DISABLE_ALL,
            "basic": ort.GraphOptimizationLevel.ORT_ENABLE_BASIC,
            "extended": ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED,
            "all": ort.GraphOptimizationLevel.ORT_ENABLE_ALL,
        }[self.graph]
        for pool in ("intra", "inter"):
            options.add_session_config_entry(f"session.{pool}_op.allow_spinning", str(int(self.spin)))
        return options


class KokoroError(Exception):
    """An unavailable or failed local synthesis resource."""


def list_voices(model_dir: Path) -> list[str]:
    """List the installed English voice identifiers."""
    return sorted(
        path.stem
        for path in (model_dir / "voices").glob("*.bin")
        if path.is_file() and _ENGLISH_VOICE.fullmatch(path.stem)
    )


def split_phonemes(phonemes: str) -> Iterator[str]:
    """Keep inputs within the practical limit, preferring sentence boundaries."""
    remaining = phonemes.strip()
    while len(remaining) > MAX_CHUNK:
        window = remaining[:MAX_CHUNK + 1]
        sentence_ends = [match.end() for match in _SENTENCE_END.finditer(window)]
        # A sentence boundary near the limit preserves context without tiny chunks.
        if sentence_ends and sentence_ends[-1] >= MAX_CHUNK // 2:
            end = sentence_ends[-1]
        else:
            end = window.rfind(" ")
        if end <= 0:
            raise ValueError(f"A single phoneme sequence exceeds {MAX_CHUNK} tokens.")
        yield remaining[:end].rstrip()
        remaining = remaining[end:].lstrip()
    if remaining:
        yield remaining


class Kokoro:
    """Load a local Kokoro ONNX session and reuse it across synthesis calls."""

    def __init__(
        self, model_dir: Path, device: str, *, model_name: str = "model.onnx",
        cpu: CpuExecution | None = None,
    ) -> None:
        """Open the model with the selected execution provider."""
        if not MODEL_NAME.fullmatch(model_name):
            raise ValueError(f"Invalid Kokoro ONNX filename {model_name!r}.")
        import numpy as np
        import onnxruntime as ort

        self._np = np
        self._model_dir = model_dir
        self._phonemizers = {}
        self._voices = {}
        self._voices_available = list_voices(model_dir)
        model = model_dir / "onnx" / model_name
        tokenizer = model_dir / "tokenizer.json"
        for path in (model, tokenizer):
            if not path.is_file():
                raise KokoroError(f"Missing {path}. Run scripts/download_kokoro.py.")
        self._vocab = json.loads(tokenizer.read_text(encoding="utf-8"))["model"]["vocab"]

        provider = PROVIDERS[device]
        if provider not in ort.get_available_providers():
            raise KokoroError(f"{provider} unavailable. For GPU, install the CUDA extra.")
        provider_options = {}
        if device == "gpu":
            options = ort.SessionOptions()
            options.intra_op_num_threads = THREADS
            ort.preload_dlls()
            # Avoid exhaustive cuDNN searches when input lengths change.
            provider_options["cudnn_conv_algo_search"] = "HEURISTIC"
        else:
            options = (cpu or CpuExecution()).session_options()
        try:
            self.session = ort.InferenceSession(
                str(model), options, providers=[(provider, provider_options)]
            )
        except Exception as error:
            raise KokoroError(f"Unable to load {model} with {provider}: {error}") from error
        if self.session.get_providers()[0] != provider:
            raise KokoroError(f"Could not initialize {provider}. Check the CUDA setup.")
        # Preserve provider errors for the user when a GPU run fails.
        self.session.disable_fallback()

    def phonemize(self, text: str, voice: str) -> list[str]:
        """Convert English text to pronounceable model input chunks."""
        from misaki.en import G2P
        import spacy

        if voice not in self._voices_available:
            raise ValueError(f"Unknown or missing voice {voice!r}. Use --list-voices.")
        if not text.strip():
            raise ValueError("Input text must contain spoken words or numbers.")
        british = voice.startswith("b")
        if british not in self._phonemizers:
            if not spacy.util.is_package("en_core_web_sm"):
                raise KokoroError("Install the pinned English tagger en_core_web_sm.")
            self._phonemizers[british] = G2P(
                trf=False, british=british, fallback=None, unk=_UNKNOWN
            )
        phonemes, _ = self._phonemizers[british](text)
        unknown = phonemes.count(_UNKNOWN)
        if unknown:
            logger.warning("Skipped unpronounced text (%d unknown markers).", unknown)
        filtered = "".join(phone for phone in phonemes if phone in self._vocab)
        if not any(phone.isalpha() for phone in filtered):
            raise ValueError("The input contains no pronounceable English text.")
        return list(split_phonemes(filtered))

    def synthesize(
        self, text: str, voice: str = DEFAULT_VOICE, speed: float = 1.0
    ) -> Iterator[NDArray[np.float32]]:
        """Yield native 24 kHz samples for each successive inference chunk."""
        if not MIN_SPEED <= speed <= MAX_SPEED:
            raise ValueError("Speech speed must be between 0.5 and 2.0.")
        chunks = self.phonemize(text, voice)
        np = self._np
        if voice not in self._voices:
            path = self._model_dir / "voices" / f"{voice}.bin"
            pack = np.fromfile(path, dtype="<f4")
            if pack.size != _VOICE_ROWS * _STYLE_WIDTH:
                raise KokoroError(f"Unexpected size for {path}. Verify the download.")
            self._voices[voice] = pack.reshape(_VOICE_ROWS, _STYLE_WIDTH)
        for chunk in chunks:
            ids = [self._vocab[phone] for phone in chunk]
            voice_pack = self._voices[voice]
            inputs = {
                "input_ids": np.array([[0, *ids, 0]], dtype=np.int64),
                "style": voice_pack[len(ids) - 1:len(ids)],
                "speed": np.array([speed], dtype=np.float32),
            }
            try:
                waveform = self.session.run(["waveform"], inputs)[0]
            except Exception as error:
                raise KokoroError(f"Inference failed for voice {voice!r}: {error}") from error
            yield waveform.reshape(-1)


def write_pcm_wav(target: BinaryIO, chunks: Iterator[NDArray[np.float32]]) -> float:
    """Encode mono PCM16 at the native rate and return its duration in seconds."""
    import numpy as np

    frames = 0
    with wave.open(target, "wb") as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for samples in chunks:
            if samples.size == 0 or not np.isfinite(samples).all():
                raise KokoroError("Kokoro returned empty or non-finite audio.")
            scaled = np.multiply(samples, 32768)
            np.rint(scaled, out=scaled)
            np.clip(scaled, -32768, 32767, out=scaled)
            pcm = scaled.astype("<i2", order="C")
            wav.writeframesraw(memoryview(pcm).cast("B"))
            frames += samples.size
        if frames == 0:
            raise KokoroError("Kokoro returned no audio frames.")
    return frames / SAMPLE_RATE


def write_wav(path: Path, chunks: Iterator[NDArray[np.float32]]) -> float:
    """Atomically write mono PCM16 WAV and return its duration in seconds."""
    if path.suffix.lower() != ".wav":
        raise ValueError("The output path must end in .wav.")
    with NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as target:
        temporary = Path(target.name)
    try:
        with temporary.open("wb") as target:
            duration = write_pcm_wav(target, chunks)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return duration
