# Models

This directory holds local copies of model weights and voice assets. **Its contents are never committed.** Git ignores everything here except this file.

POC 01 uses the Kokoro-82M v1.0 ONNX export and English voice packs in `models/kokoro-v1.0/`. Follow the [setup instructions](../README.md#getting-started) to download and verify them. Use `py -3.10 scripts/download_kokoro.py --verify-only` to recheck the files offline.

Add `--variants` to download or verify the seven experimental POC 04 exports from the same revision. The reference model and English assets have their own checksum list. [Experimental model notices](../THIRD_PARTY_NOTICES.md#poc-04-experimental-model-exports).

## Rules

- Download models explicitly, by following documented instructions or running a script. Nothing in the project downloads models automatically.
- Record each model's source URL, exact revision, SHA-256 checksum, and license in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- Verify checksums after downloading.
- Model weights and voices may have licenses that differ from the project license. Check them before use and before publishing any generated audio.
- Prefer ONNX or safetensors formats. Pickle-based formats (`.pt`, `.pth`, `.ckpt`, `.pkl`) can execute code when loaded. Use them only from trusted sources.

## Suggested layout

```text
models/
└── <engine>/
    └── <model>-<revision>/
        ├── <model files>
        └── SHA256SUMS
```
