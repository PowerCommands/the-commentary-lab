# Native runtime memory investigation

POC 06 observed a 1,519.04 MiB resident peak and 67.34 MiB of resident growth in the second half of a 60-minute run. This investigation compares managed memory, Windows private commit, working set, and allocator policies on the same Windows x64 platform. [POC 06 sustained benchmark](2026-12-06-kokoro-native-runtime-qualification.md#sustained-operation)

## Resource ownership

| Resource | Lifetime and observed behavior |
|---|---|
| ONNX inputs and results | Each chunk scopes the three input `OrtValue`s, the run options and the result collection with `using`. The output is copied to managed floats before the results are disposed. The session owns its native execution resources and is disposed on worker exit. A released tensor may leave unused blocks in an ONNX arena for reuse. |
| Weights, tokenizer and voices | The verified 310.45 MiB graph and tokenizer initialize one persistent CPU session. The worker loads each voice's fixed-size array on first use and retains at most 28 arrays, totaling 13.95 MiB across all voices. POC 07 reads into the final float array directly. |
| Linguistic data and dictionary | One native frontend handle supports the two accents. The frontend frees its native returned buffers after copying, and disposal releases the handle. Application terms are validated and indexed at startup. Text spans, normalized tokens and chunks are request-scoped. The application dictionary's file, entry and expansion limits bound the work. |
| Audio and serialization | Float chunks, assembled segments and the complete PCM16 WAV are request-scoped. POC 07 writes Base64 JSON in 24 KiB input segments so wire serialization avoids a full extra Base64 buffer. This preserves the complete protocol line and WAV bytes. Generation and publication have different memory peaks. |
| Queues and cancellation | One active request and at most four waiting jobs have cancellation sources. Queued cancellation removes and disposes its job immediately. Active jobs dispose their source and clear the active reference at completion, cancellation or output failure. Rejected requests create no pending job. |

[Inference lifetime](../../src/runtime-dotnet/Kokoro.cs) · [Linguistic frontend](../../src/runtime-dotnet/EnglishFrontend.cs) · [Audio assembly](../../src/runtime-dotnet/SpeechRenderer.cs) · [Protocol publication](../../src/runtime-dotnet/Protocol.cs) · [Queue lifetime](../../src/runtime-dotnet/Worker.cs)

## Allocator comparisons

Each probe ran 180 seconds with 30 paced requests, repeated voice changes, short/medium/long passages and the example pronunciation dictionary. Each of the three bursts delivered ten requests, idle time, and regular process and managed checkpoints. The first burst also exercised queue saturation, active and queued cancellation, and FIFO recovery. All four probes finished without unexpected failures. The same developer system and pinned ONNX CPU version were used. The managed writer changed between probe builds, and short sequential trials overlapped the POC 06 baseline. Timing differences from these probes alone have limited precision. [Stability harness](../../scripts/runtime_stability.py) · [ONNX arena behavior](https://onnxruntime.ai/docs/get-started/with-c.html#memory-arena)

| CPU allocation policy | Final resident (MiB) | Final private commit (MiB) | Peak resident (MiB) | Estimated managed bytes at final (MiB) | Median short / medium / long (s) |
|---|---:|---:|---:|---:|---:|
| Standard arena | 1,466.14 | 1,490.92 | 1,466.19 | 80.83 | 0.871 / 3.384 / 10.347 |
| Direct CPU allocations | 479.43 | 445.74 | 820.66 | 80.81 | 1.208 / 4.769 / 13.057 |
| Arena growing by requested size | 1,828.05 | 1,794.00 | 1,828.10 | 59.87 | 0.842 / 3.618 / 11.391 |
| Arena reclaim after large chunks | 776.54 | 964.05 | 1,123.07 | 41.34 | 0.892 / 3.519 / 11.228 |

With the same worker binary, disabling the arena reduced private commit by about 1,045 MiB while estimated managed memory stayed within 0.02 MiB. This isolates most of the retained memory in that comparison to ONNX native allocation behavior. The request-size growth strategy retained still more private memory. Direct allocation reduced idle memory further, at a roughly 26–41% median latency cost across the three probe passages. The candidate uses ONNX's normal reusable CPU arena with selective reclamation of unused regions after chunks of at least 250 phones. The code applies the request to ONNX as part of inference. The compact arena experiment was retired.

The reclaim probe returned a lower resident set and private commit, with the remaining native allocation dependent on input shape, execution history and whether an arena region contains live data. The default policy doesn't force garbage collection, trim a Windows working set or restart the worker. Use `--cpu-arena enabled` and `--cpu-arena disabled` for direct diagnostics against the candidate. Their results can differ from the early probe builds because of the change to output serialization.

## Windows and managed measurements

The Windows process counters measure resident RAM, lifetime resident peak and private committed bytes. The worker's optional `health.memory` fields measure estimated current managed allocation and heap, fragmentation and commit at the last GC. Those heap snapshots have different sampling semantics from Windows current private bytes. Published results retain both quantities, with no inference of exact native live bytes from their subtraction.

An independent Windows `VirtualQueryEx` snapshot at 21:03 local time showed about 1,434 MiB private committed address regions in the preserved worker, 958 MiB in the POC 07 1.23.0 60-minute worker and 983 MiB in its four-hour worker. Mapped and image commit stayed within about 2 MiB across the three snapshots. These are region-type totals and include managed allocations in private regions. They give a native retention indicator alongside allocator comparisons and managed counters. They provide no allocation stacks or per-operator ownership.

Microsoft `dotnet-counters` 10.0.750501 sampled `System.Runtime` EventPipe metrics in the preserved worker every 15 seconds from roughly six minutes after readiness. Managed commit at the last GC ranged from 30.36 to 100.25 MiB, with a median of 51.95 MiB and a final reading of 100.25 MiB. The process handle count increased around diagnostic attachment and varied between 284 and 287 in subsequent observations. Raw metrics for heap by generation, total allocation and last collection commit are in `output/benchmarks/poc-07/baseline-managed.csv`. The POC 07 harness added process snapshots before and after each burst and at final idle. Sustained reports use actual elapsed time and report windows that exclude initial warmup. [Sustained benchmark procedure](2026-12-06-kokoro-final-runtime-qualification.md#reproduce)

To reproduce the EventPipe sample, use the signed Microsoft NuGet `dotnet-counters` 10.0.750501 package with SHA-256 `5b4e39b182b5d4e23ef4501101081b6adfa3ca8f9368cbf1c084b8eb7cba3090`. Set `$workerPid` to the preserved worker's PID and `$counters` to its extracted `tools/net8.0/any/dotnet-counters.dll` path. [Diagnostic tool package](https://www.nuget.org/packages/dotnet-counters/10.0.750501)

```powershell
dotnet $counters collect -p $workerPid --refresh-interval 15 --counters 'System.Runtime[dotnet.gc.last_collection.heap.size,dotnet.gc.last_collection.memory.committed_size,dotnet.gc.heap.total_allocated,dotnet.gc.collections,dotnet.process.memory.working_set]' -o output/benchmarks/poc-07/baseline-managed.csv
```

## Sustained comparison

The serviced ONNX Runtime 1.32.0 build's three-minute probe with the same reclaim policy ended at about 756 MiB resident and 962 MiB private commit, with a 1,123 MiB resident peak. These measured values are close to the earlier 1.23.0 reclaim probe. The probes ran at different times with concurrent local work.

The preserved worker's hour ended at 1,425.95 MiB resident and 1,506.84 MiB private commit, with a 1,504.82 MiB resident peak. Midpoint to final resident changed by −19.20 MiB and private commit rose 52.18 MiB. Both values are needed to interpret retention. The POC 07 1.23.0 hour ended at 765.27 MiB resident and 974.09 MiB private commit, with a 1,354.19 MiB resident peak. Its second-half pre-burst private commit median was 978.61 MiB, and its maximum was 1,512.72 MiB. Commit fluctuated while post-idle resident and managed values were lower. The same-binary allocator probe and this comparison support the interpretation that ONNX arena reuse and reclamation account for much of the observed retention. [Same-machine sustained reference](2026-12-06-kokoro-final-runtime-qualification.md#same-machine-poc-06-sustained-reference)

The maintainer interrupted the serviced matched hour and both four-hour runs. The last snapshots preserve measurements before forced exit. The four-hour runs are no longer acceptance requirements.

| Interrupted run | Last snapshot resident (MiB) | Last snapshot private commit (MiB) | Last snapshot estimated managed bytes (MiB) | Last GC managed commit (MiB) |
|---|---:|---:|---:|---:|
| POC 07 1.23.0 mixed | 762.81 | 990.61 | 29.79 | 81.42 |
| POC 07 1.32.0 matched hour | 837.70 | 1,495.54 | 16.19 | 58.79 |
| POC 07 1.32.0 mixed | 767.90 | 977.25 | 61.23 | 54.64 |

After 300 seconds, the 1.32.0 mixed run's pre-burst private commit median was 1,015.55 MiB, while the matched-hour run's median was 984.64 MiB with a sampled maximum of 1,521.05 MiB. The degree of retention depends on the workload. These results explain much of the memory pattern observed so far. The available checkpoints leave the longer-term upper bound of the serviced runtime unverified. [Interrupted checkpoints](2026-12-06-kokoro-final-runtime-qualification.md#interrupted-checkpoints)
