# Models

This directory holds local copies of model weights and voice assets. **Its contents are never committed.** Git ignores everything here except this file.

No models are used yet. The first phase that needs a model (POC 01) will document how to obtain it.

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
