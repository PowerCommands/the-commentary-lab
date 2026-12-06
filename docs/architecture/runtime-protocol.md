# Standalone worker protocol v1

Launch one child using absolute paths and an argument vector. Both Windows ZIPs include their application, runtime dependencies, and model resources. The current directory can be anywhere. Pass `--model-dir` to use a different local asset directory and `--manifest` to supply its checksum manifest. See the [native installation layout](windows-distribution.md) and [C# example](../../examples/runtime-csharp/README.md).

For the self-contained Windows x64 .NET worker:

```powershell
& "$runtime/CommentaryWorker.exe" --cpu-profile balanced
```

For the Python worker:

```powershell
& "$runtime/python/python.exe" -B "$runtime/worker.py"
```

## CPU and model selection

Choose the CPU execution profile when the process starts. The default launch uses the original four intra-operation threads, sequential execution, full graph optimization, and thread spinning. Individual flags override the selected preset.

| `--cpu-profile` | Intra-operation threads | Spinning | Typical use |
|---|---:|---|---|
| `default` | 4 | On | Existing installs using the original settings |
| `balanced` | 2 | Off | General-purpose integration starting point |
| `low-impact` | 1 | Off | Tight host CPU budget with room for higher synthesis latency |
| `performance` | 4 | Off | Dedicated CPU headroom or offline generation |

```powershell
& "$runtime/python/python.exe" -B "$runtime/worker.py" --cpu-profile balanced
```

Use `--intra-threads` for the intra-operation thread count, `--inter-threads` to configure the parallel graph scheduler, and `--execution sequential|parallel` to select the scheduler. Use `--graph disabled|basic|extended|all` for graph optimizations, and `--spin` or `--no-spin` for thread spinning. A zero inter-operation count lets ONNX Runtime choose the pool size when parallel execution uses it. [CPU measurements](../benchmarks/2026-12-06-kokoro-runtime-optimization.md).

The archive selects its packaged graph at startup. For an external asset directory, `--model` selects the ONNX filename under its `onnx/` directory, and `--manifest` supplies the checksum manifest covering that graph, tokenizer, and voice packs. The .NET worker supports only the reference `model.onnx`. Start a fresh worker to change CPU or model settings. CPU profiles are startup arguments. Synthesis request profiles continue to express delivery settings in protocol v1.

The POC 07 native worker asks ONNX Runtime to reclaim unused CPU arena regions after inference on chunks of 250 phones or more. This retains arena reuse on ordinary requests. Native launch option `--cpu-arena enabled` keeps the standard arena policy, and `--cpu-arena disabled` uses direct CPU allocation for diagnostics. `--memory-diagnostics` adds a `memory` object to native `health` replies with current managed bytes, total allocation and Gen 2 collection count, plus heap, committed and fragmented bytes at the last GC. It does not force collection. These options require a new worker process.

## Requests and responses

Pipe stdin and stdout. Drain stderr separately for diagnostics. Send one UTF-8 JSON object per line, terminated by LF or CRLF. Responses are UTF-8 JSON objects, with LF delimiters and escaped non-ASCII characters. The worker sends `starting` immediately, then `ready` after verification, CPU model load, and English frontend preparation. An integrity or initialization error has a null ID and is followed by exit status 1. Wait for readiness before issuing commands. Protocol and runtime versions are separate fields.

```json
{"event":"starting","id":null,"version":"0.1.0-poc.7.1","protocol":1}
{"event":"ready","id":null,"version":"0.1.0-poc.7.1","protocol":1,"sample_rate":24000,"queue_capacity":4,"asset_verification_seconds":0.3,"model_load_seconds":0.8,"language_init_seconds":1.5}
```

Use a unique `id` per command, with 1–64 ASCII letters, digits, dots, underscores or hyphens. Responses echo the command ID. Correlate by ID because control replies can arrive while a different synthesis request is running. Hosts should use one writer and continuously read both child output streams. An ID that is already queued or active yields a null-ID `duplicate_id` error so the original request retains its terminal response.

| Request | Response |
|---|---|
| `{"id":"h1","op":"health"}` | `health` includes `ready`, `active`, `queued`, `queue_capacity`, `version` and `protocol`. |
| `{"id":"v1","op":"voices"}` | `voices` includes the installed English voice IDs and all profile names. |
| `{"id":"say1","op":"synthesize","voice":"bm_george","text":"Welcome to the lab.","profile":"conversational","speed":1.05}` | `accepted` followed by exactly one `completed`, `cancelled`, or `error` while the pipe remains available. Validation and queue rejections send only `error`. |
| `{"id":"c1","op":"cancel","target":"say1"}` | `cancelling` echoes `target` and its previous state, or `error` with `not_pending` if it already completed or was never queued. |
| `{"id":"s1","op":"shutdown"}` | `shutting_down`, then `stopped` after earlier requests reach their terminal states. The process exits with status 0. Closing stdin also drains accepted work and exits. |

Use one `text` string or a `segments` array of up to 32 entries. The voice is required. `profile` defaults to `neutral`. Available presets are `neutral`, `conversational`, `excited`, `dramatic`, `urgent`, `disappointed`, and `analytical`. Optional top-level `speed` and `fade_ms` override the named preset. Segment speed can override that default. Rate spans 0.5–2.0, fades span 0–100 ms, and segment pauses span 0–10,000 ms. Pauses and fades use integer milliseconds. A trailing pause is invalid. The request limits are 4,000 Unicode code points of text and 64 KiB per JSON line including its terminator.

```json
{"id":"say2","op":"synthesize","voice":"am_michael","profile":"dramatic","segments":[{"text":"Our next guest is [Siobhan](/ʃəvˈɔn/).","pause_after_ms":550},{"text":"Please welcome her.","speed":1.04}],"include_phonemes":true}
{"event":"accepted","id":"say2"}
{"event":"error","id":"bad1","code":"invalid_request","message":"Select an installed voice from the voices response."}
```

Both workers accept literal pronunciation overrides using `[word](/IPA/)` with the Kokoro phone inventory. The .NET frontend handles ordinary text around each override as separate spans. This can change nearby pronunciation or punctuation compared with Misaki. The .NET worker rejects NUL in text because its frontend uses native UTF-8 strings. `include_phonemes` optionally returns the filtered provider chunks for each segment. Text and segment boundaries are caller-supplied. The preset changes rate and, where configured, fades.

### Application pronunciation dictionary

The native worker accepts an optional `--pronunciation-dictionary FILE` startup argument. Supply a trusted local UTF-8 JSON file. Use an absolute path or a path relative to the child's working directory. The worker reads it once before `ready`. Restart the child to change it. With the argument omitted, built-in corrections and the default frontend apply. An explicitly configured missing, unreadable, malformed, or invalid file emits `error` with `id: null` and `code: "invalid_configuration"`, then exits with status 1. Invalid launch arguments exit with status 2 and a stderr message.

```json
[
  {"text":"Nguyen","ipa":"wˈɪn"},
  {"text":"Worcester","en-us":"wˈʊstɚ","en-gb":"wˈʊstə"},
  {"text":"Worcester Square","ipa":"wˈʊstə skwˈɛɹ"}
]
```

Each entry requires `text` and at least one of `ipa` (shared), `en-us`, or `en-gb`. Voice prefixes `a` and `b` select the accent. The accent-specific value takes precedence over the shared value. A term with no applicable value for an accent falls through to another match or the frontend. Values use Kokoro's IPA-based vocabulary from `models/tokenizer.json`, including its model-specific symbols. Each value needs a letter and only supported characters. Use `include_phonemes` to inspect the result.

Explicit inline annotations take precedence. In each remaining text span the worker scans left to right, trying the longest applicable application term, then a built-in term, then the native frontend. Matching uses complete tokens, Unicode NFC, ordinal case-insensitive comparison, and equivalent straight and curly apostrophes. Internal apostrophes and hyphens are part of words. Literal periods allow abbreviations. Whitespace between tokens can vary. Other punctuation forms a boundary. Adjacent words use the default frontend as separate spans, so listen for changes in nearby stress and timing. For ambiguous date strings, provide spoken dates such as `December sixth, twenty twenty-six` or `the sixth of December, twenty twenty-six`.

The worker accepts up to 256 KiB with an optional UTF-8 BOM, 2,048 entries, 120 characters and 12 tokens per term, and 128 phoneme characters per value after trimming. It rejects duplicate normalized terms, duplicate fields, unknown fields, and malformed UTF-8 or JSON. Dictionary expansion is limited to 16,000 phoneme characters per segment. The repository and ZIP include an [example dictionary](../../examples/runtime-csharp/pronunciations.json) to opt into. The names have multiple regional and personal pronunciations. Set the variants appropriate to your application.

For .NET inference diagnostics, put `phoneme_chunks` in place of `text` at the request or segment level. Each array takes one to 32 pre-segmented Kokoro strings with at most 400 supported phones per chunk and 4,000 characters for the whole request. Use ordinary `text` and `segments` for requests that need to run against both workers.

A `completed` response includes `wav_base64` plus `voice`, `channels`, `sample_width` in bytes, `sample_rate`, `audio_seconds`, `segment_frames`, `pause_frames`, and `inference_chunks`. Decode Base64 to get a complete RIFF/WAVE byte buffer containing mono 24 kHz PCM16. For example, abbreviated here with the audio bytes elided:

```json
{"event":"completed","id":"say2","voice":"am_michael","channels":1,"sample_width":2,"sample_rate":24000,"audio_seconds":3.55,"segment_frames":[36000,36000],"pause_frames":[13200],"inference_chunks":2,"first_waveform_seconds":0.4,"render_seconds":0.8,"wav_ready_seconds":0.81,"wav_base64":"<base64 WAV>"}
```

`first_waveform_seconds` measures when the first ONNX chunk returned, relative to the start of background work. `render_seconds` ends at completed float assembly, and `wav_ready_seconds` includes PCM encoding. From the host's perspective the complete result first becomes playable after transfer and decoding.

There is one synthesis thread and a FIFO with up to four waiting jobs in addition to the active job. Queued cancellation removes the job immediately. Active cancellation is cooperative at chunk boundaries. A running native inference call finishes before the job stops. The cancelled job receives `cancelled` on its own ID, coordinated with result publication. Once the host sends `shutdown`, it should send no more requests and keep reading until `stopped`. Hosts should set operation deadlines and can terminate an unresponsive child after a graceful shutdown attempt.

Error codes are `invalid_json`, `line_too_large`, `invalid_request`, `duplicate_id`, `queue_full`, `not_pending`, `invalid_text`, `synthesis_failed`, `asset_verification_failed`, `initialization_failed`, and `invalid_configuration` (.NET startup). Errors include a human-readable `message`. Invalid JSON or uncorrelatable IDs return a null ID. `queue_full` is retryable. Other request-level errors leave the worker available for new work. The worker exposes no network listener.

## Host lifecycle and resource use

- Start the worker asynchronously and continuously read stdout and stderr. Correlate replies by ID and serialize writes. Keep process startup, pipe reads, Base64 decoding, and WAV handling off the application's main and audio callback threads.
- Keep one persistent worker and bound the application's own pending requests and audio buffers. Use the four waiting slots for brief bursts. Retire stale work or skip it before sending, and retry `queue_full` only if the request is still valuable. Keep control calls responsive by consuming large completed responses promptly.
- Use separate deadlines for startup, per-job completion, and shutdown. Choose them with the launch and synthesis distributions on target hardware. Completion can include waiting behind up to four other jobs. A cancellation command and its target have different IDs. Its acknowledgment can arrive while a native inference call is still running.
- On normal shutdown, stop submitting new jobs and drain through `stopped`. On deliberate stdin closure, keep draining stdout until the child exits. If the child exits unexpectedly or its pipe breaks, fail all outstanding requests. Its queue and process-local state are lost. Relaunch with the same trusted configuration only after the old process has exited, await a new `ready`, then rediscover voices. Retry only requests the host still wants and has yet to play.
- Limit process restarts after repeated initialization failures and surface stderr to the host diagnostic channel. If both stdout and stderr are drained and the child still exceeds the shutdown deadline, terminate it and close the pipes. Each child owns its ONNX session and memory, so budget for additional CPU and working set before starting multiple workers.
- On the POC 07 worker, closing just the host's read end of stdout causes the next attempted protocol write to end the worker with status 1. Pending work is retired and any running native inference can finish before exit. On an idle child, close stdin or send `shutdown` to end the process.
- Use a trusted installation directory, parent directories, local model directory, manifest and process environment. POC 07 checks a 256 KiB UTF-8 manifest and rejects device paths, traversal, and reparse points at the supplied model root and manifest and within its asset entries. Protect the install tree and customized asset sources from concurrent changes. The worker limits default Windows DLL lookup to the application and system directories after the .NET host has started.
