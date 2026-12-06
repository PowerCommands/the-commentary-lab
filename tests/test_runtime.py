# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Exercise the runtime framing and concurrency offline with a small fake engine."""

import base64
import hashlib
import io
import json
import tempfile
import unittest
import wave
from pathlib import Path
from queue import Queue
from threading import Event, Thread

import numpy as np

from commentary_lab.runtime import SynthesisRequest
from commentary_lab.worker import (
    CPU_PROFILES, MAX_LINE, QUEUE_CAPACITY, Worker, verified_voices, verify_assets,
)


class _Input:
    def __init__(self) -> None:
        self.messages = Queue()

    def readline(self, limit: int) -> bytes:
        return self.messages.get(timeout=8)

    def send(self, command: str, request_id: str, **fields: object) -> None:
        self.messages.put(json.dumps({"op": command, "id": request_id, **fields}).encode() + b"\n")


class _Output:
    def __init__(self) -> None:
        self.messages = Queue()

    def write(self, line: bytes) -> None:
        self.messages.put(json.loads(line))

    def flush(self) -> None:
        pass


class _Engine:
    def __init__(self) -> None:
        self.started = Event()
        self.release = Event()
        self.calls = []

    def synthesize(self, text: str, voice: str, speed: float):
        self.calls.append((text, voice, speed))
        if text == "Hold":
            self.started.set()
            if not self.release.wait(timeout=8):
                raise RuntimeError("The test did not release its blocked synthesis call.")
        if text == "Unpronounceable":
            raise ValueError("There are no phonemes.")
        yield np.array([-.5, .25, 1], dtype=np.float32)

    def phonemize(self, text: str, voice: str) -> list[str]:
        return ["a"]


class ProtocolTests(unittest.TestCase):
    """Verify ordering, backpressure, request-local errors and complete WAV output."""

    def setUp(self) -> None:
        self.source = _Input()
        self.output = _Output()
        self.engine = _Engine()
        worker = Worker(self.engine, ["bm_george"], self.output)
        self.thread = Thread(target=worker.serve, args=(self.source,))
        self.thread.start()
        self.addCleanup(self.stop)

    def stop(self) -> None:
        """Release and stop the test worker after a failure or normal shutdown."""
        self.engine.release.set()
        self.source.messages.put(b"")
        self.thread.join(timeout=10)
        self.assertFalse(self.thread.is_alive())

    def expect(self, event: str, request_id: str | None) -> dict:
        """Read a response and enforce its event and correlation ID."""
        reply = self.output.messages.get(timeout=8)
        self.assertEqual((reply["event"], reply["id"]), (event, request_id))
        return reply

    def test_queue_and_cancellation(self) -> None:
        self.source.send("synthesize", "hold", text="Hold", voice="bm_george")
        self.expect("accepted", "hold")
        self.assertTrue(self.engine.started.wait(timeout=5))
        for index in range(QUEUE_CAPACITY):
            self.source.send("synthesize", f"q{index}", text=str(index), voice="bm_george")
            self.expect("accepted", f"q{index}")
        self.source.send("synthesize", "overflow", text="Hello", voice="bm_george")
        self.assertEqual(self.expect("error", "overflow")["code"], "queue_full")
        self.source.send("health", "q0")
        self.assertEqual(self.expect("error", None)["code"], "duplicate_id")
        self.source.send("health", "status")
        self.assertEqual(self.expect("health", "status")["queued"], QUEUE_CAPACITY)
        self.source.send("cancel", "cq", target="q0")
        self.assertEqual(self.expect("cancelling", "cq")["state"], "queued")
        self.expect("cancelled", "q0")
        self.source.send("cancel", "ca", target="hold")
        self.assertEqual(self.expect("cancelling", "ca")["state"], "active")
        self.source.send("shutdown", "done")
        self.expect("shutting_down", "done")
        self.engine.release.set()
        self.expect("cancelled", "hold")
        for index in range(1, QUEUE_CAPACITY):
            self.expect("completed", f"q{index}")
        self.expect("stopped", "done")
        self.assertEqual([call[0] for call in self.engine.calls], ["Hold", "1", "2", "3"])

    def test_protocol_recovers_and_outputs_native_wav(self) -> None:
        self.source.messages.put(b"\xff\n")
        self.assertEqual(self.expect("error", None)["code"], "invalid_json")
        self.source.messages.put(b"x" * (MAX_LINE + 1))
        self.source.messages.put(b"x\n")
        self.assertEqual(self.expect("error", None)["code"], "line_too_large")
        self.source.send("voices", "voices")
        self.assertEqual(self.expect("voices", "voices")["voices"], ["bm_george"])
        self.source.send("synthesize", "unknown", voice="missing", text="Hello")
        self.assertEqual(self.expect("error", "unknown")["code"], "invalid_request")
        self.source.send("synthesize", "failure", voice="bm_george", text="Unpronounceable")
        self.expect("accepted", "failure")
        self.assertEqual(self.expect("error", "failure")["code"], "invalid_text")
        parts = [{"text": "[Name](/neɪm/).", "pause_after_ms": 1}, {"text": "Next", "speed": 0.9}]
        self.source.send("synthesize", "audio", voice="bm_george", segments=parts,
                         profile="excited", include_phonemes=True)
        self.expect("accepted", "audio")
        reply = self.expect("completed", "audio")
        self.assertEqual(reply["pause_frames"], [24])
        self.assertEqual(reply["phonemes"], [["a"], ["a"]])
        self.assertEqual(self.engine.calls[-2:], [
            ("[Name](/neɪm/).", "bm_george", 1.05), ("Next", "bm_george", .9)
        ])
        with wave.open(io.BytesIO(base64.b64decode(reply["wav_base64"])), "rb") as wav:
            self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 24000))
            samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
            self.assertEqual(samples[:3].tolist(), [-16384, 8192, 32767])
            self.assertEqual(samples[3:27].tolist(), [0] * 24)

    def test_eof_drains_accepted_requests(self) -> None:
        self.source.send("synthesize", "last", voice="bm_george", text="Last")
        self.source.messages.put(b"")
        self.expect("accepted", "last")
        self.expect("completed", "last")
        self.thread.join(timeout=5)
        self.assertFalse(self.thread.is_alive())


class ValidationTests(unittest.TestCase):
    """Check request limits and local integrity failures."""

    def test_invalid_presets_and_delivery_settings(self) -> None:
        base = {"voice": "bm_george", "text": "Hello."}
        invalid = (
            {**base, "text": "\ud800"}, {**base, "speed": True},
            {**base, "profile": ["neutral"]}, {**base, "fade_ms": 101},
            {**base, "segments": []}, {**base, "include_phonemes": 1},
            {**base, "text": "A" * 4001},
            {"voice": "bm_george", "segments": [{"text": "Last", "pause_after_ms": 1}]},
        )
        for fields in invalid:
            with self.subTest(settings=list(fields)), self.assertRaises(ValueError):
                SynthesisRequest.parse(fields, ["bm_george"])

    def test_asset_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "hashes.txt"
            asset = root / "model.onnx"
            data = b"expected"
            manifest.write_text(f"{hashlib.sha256(data).hexdigest()}  model.onnx\n", encoding="ascii")
            with self.assertRaisesRegex(ValueError, "Missing asset"):
                verify_assets(root, manifest)
            asset.write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                verify_assets(root, manifest)
            asset.write_bytes(data)
            self.assertEqual(verify_assets(root, manifest), [Path("model.onnx")])

    def test_selected_model_and_voices_must_be_verified(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "hashes.txt"
            files = ("onnx/model_q4.onnx", "tokenizer.json", "voices/bm_george.bin")
            for name in (*files, "onnx/model.onnx", "voices/af_heart.bin"):
                asset = root / name
                asset.parent.mkdir(parents=True, exist_ok=True)
                asset.write_bytes(name.encode("ascii"))
            manifest.write_text("".join(
                f"{hashlib.sha256(name.encode('ascii')).hexdigest()}  {name}\n" for name in files
            ), encoding="ascii")
            self.assertEqual(verified_voices(root, manifest, "model_q4.onnx"), ["bm_george"])
            with self.assertRaisesRegex(ValueError, "selected model"):
                verified_voices(root, manifest, "model.onnx")

    def test_cpu_profiles_map_to_session_options(self) -> None:
        from onnxruntime import ExecutionMode, GraphOptimizationLevel

        for name, threads, spinning in (("low-impact", 1, "0"), ("balanced", 2, "0"),
                                        ("performance", 4, "0")):
            with self.subTest(profile=name):
                options = CPU_PROFILES[name].session_options()
                self.assertEqual(options.intra_op_num_threads, threads)
                self.assertEqual(options.execution_mode, ExecutionMode.ORT_SEQUENTIAL)
                self.assertEqual(options.graph_optimization_level,
                                 GraphOptimizationLevel.ORT_ENABLE_ALL)
                self.assertEqual(options.get_session_config_entry("session.intra_op.allow_spinning"),
                                 spinning)


if __name__ == "__main__":
    unittest.main()
