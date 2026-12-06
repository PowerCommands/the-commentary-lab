# POC 06 – Native Runtime Qualification and Release Readiness

## 1. Executive summary

**CONDITIONAL GO for technical integration.** The Windows x64 candidate adds local pronunciation dictionaries and targeted English corrections to the Python-free Kokoro FP32 worker. It preserves protocol v1 and all 28 voices. All 88 matched-input PCM16 WAVs reproduced the Python reference byte for byte. The sustained run completed 515 syntheses with zero unexpected failures, and two independent builds produced the same ZIP hash. Commercial release remains subject to dependency and redistribution review, clean-machine validation, and maintainer listening.

## 2. POC 05 baseline

POC 05 established the self-contained .NET 10 worker, direct CPU ONNX Runtime, and the same FP32 model and voice packs as the POC 04 Python reference. It matched 62 of 62 explicit phoneme pairs and 50 of 62 natural-text pairs. Its Balanced baseline was 1.18 s to ready, 386.2 MiB ready working set, and 0.72 / 3.95 / 12.83 s for warm short / medium / long text. The archive was 346.09 MiB compressed and 426.52 MiB extracted. [POC 05 report](POC-005-python-free-native-dotnet-runtime.md), [baseline benchmark](../benchmarks/2026-12-06-kokoro-dotnet-runtime.md).

## 3. Work performed

- Added the [dictionary loader](../../src/runtime-dotnet/PronunciationDictionary.cs), [runtime and frontend changes](../../src/runtime-dotnet/), [regression cases](../../tests/runtime-dotnet/Program.cs), and the [application example dictionary](../../examples/runtime-csharp/pronunciations.json).
- Extended the [listening comparison](../../scripts/dotnet_review.py), [profile benchmark](../../scripts/benchmark_dotnet_runtime.py), [sustained run](../../scripts/runtime_stability.py), [ZIP builder](../../scripts/build_dotnet_runtime.py), [isolation harness](../../scripts/validate_runtime.py), and [PowerShell helper](../../scripts/Test-DotNetRuntime.ps1).
- Updated the [host example](../../examples/runtime-csharp/Program.cs), [protocol](../architecture/runtime-protocol.md), [architecture](../architecture/overview.md), [README](../../README.md), [phase index](README.md), [benchmark index](../benchmarks/README.md), [output guide](../../output/README.md), [changelog](../../CHANGELOG.md), [notices](../../THIRD_PARTY_NOTICES.md), and [attribution](../../NOTICE). Added the [distribution guide](../architecture/windows-distribution.md), [example documentation](../../examples/runtime-csharp/README.md), and [benchmark report](../benchmarks/2026-12-06-kokoro-native-runtime-qualification.md). No source files were deleted.

## 4. Technical decisions and rationale

The existing model, session setup, voice style rows, C ABI frontend, expression controls, and WAV path remain the comparison basis. The dictionary is read once at startup and operates on text before native inference. It supports shared and accent-specific Kokoro pronunciations, with inline annotations first, then application terms, built-in corrections, and the default frontend. Longest whole-term matching, vocabulary validation, finite file and entry limits, and explicit startup failure for bad configuration make application overrides reproducible. Text retains the existing frontend for numbers, dates, and syntax outside targeted corrections.

## 5. Licensing and redistribution assessment

Primary source checks covered the pinned model and 28 voice packs, the signed NuGet inputs and .NET runtime pack, Microsoft's app-local CRT terms, and the uccharan C release's source manifest, Cargo features, and shipped data notices. The per-component record includes grants, attribution and source obligations, and alternatives if provenance remains unresolved. [Redistribution assessment](../../THIRD_PARTY_NOTICES.md#poc-06-redistribution-assessment).

The ONNX export and voice directory publish Apache-2.0 terms. Microsoft and other code licenses permit covered redistribution subject to their own conditions. Material questions remain about the original four Misaki dictionaries, inherited eSpeak-related material in compiled rule data, the precise ONNX Runtime CPU source and any MPL source delivery, and the distributor's Microsoft CRT entitlement. An English-only uccharan build could reduce what needs review. Removing its Kokoro dictionaries would require requalifying both native accents and pronunciation. The current archive remains local.

## 6. Pronunciation improvements

| Probe | Result from delivered phonemes |
|---|---|
| Siobhan and Siobhán | Both accents use `ʃəvˈɔn`, the previous inline comparison target. Inline requests may still supply a different reading. |
| Saoirse | Built-in readings use `sˈɪɹʃə` in American and `sˈɪəʃə` in British voices. The sample dictionary supplies another name variant for each accent. |
| Nguyen and Worcester | The default frontend made an attempt at Nguyen. The example dictionary applies `wˈɪn`, a selected Anglicized variant. Worcester takes an explicit rhotic US form and a non-rhotic GB form. The example also shows a Reykjavík entry. |
| St. James Street | Both accents normalize the prefixed street name to Saint James Street. A suffix such as Main St. retains the default frontend's handling. |
| Qzxwv and Zyvraq | The default native fallback still spells or attempts to pronounce them. Python skipped the tokens on the POC 05 probe. The example gives repeatable fictional readings `kˈwɪks` and `zˈɪvɹæk`. |
| Dates, times, cardinals, ordinals, decimals, percent, currency, acronyms, initialisms, homographs, and contractions | POC 05 output was preserved on the corresponding probe outside the targeted street-name correction. Slash-separated dates are spoken as numeric groups. Applications can submit a spelled-out date when the reading matters. |
| Sentences and expressive punctuation | The ellipsis, question, punctuation and segmented comparison cases matched the original native waveforms. The application dictionary can change adjacent stress when it splits text into spans. |

These are output observations and editorial choices for variant names. The listening review covers the spoken results.

## 7. Audio quality comparison

The four review voices rendered 88 cases per worker comparison. All 88 exact-input PCM16 WAVs matched Python, with 0 LSB of difference. Natural text matched Python in 64 of 88 pairs and POC 05 native in 76 of 88 pairs. All 28 expression-profile WAVs matched POC 05. Its 12 changed pairs cover the plain Siobhan take, the mixed-name probe and the St. James Street probe across all four voices. Candidate duration differences against the native baseline were −0.150 to +0.350 s. The 12 opt-in custom dictionary takes exercise distinct name, placename and invented-word readings.

All 364 WAVs passed format and checksum validation and loaded in Windows SoundPlayer. In the 88 unconfigured natural takes, both native builds reached a PCM16 rail on three samples in total. The exact-input pairs had identical rail counts. Rate controls of 0.85×, 1.0× and 1.15× produced decreasing durations on identical text for all four voices. The explicit 600 ms pause was 14,400 silent frames. A 5 ms fade affected only the 120-frame windows at each join, reached zero at the joint edges, and kept the total duration. The [expression controls](../../scripts/expression_cases.py) define the repeatable inputs.

Open `output/audio/poc-06/blind.html` first for the randomized POC 05 and POC 06 takes. Use `index.html` for identification, Python reference, forced phonemes, and dictionary tracks. `comparisons.json` contains phonemes, duration, signal, and WAV hash measurements. `controls.json` contains the separate rate and fade verification. Maintainer listening approval is outstanding.

## 8. Performance comparison

Balanced reached readiness in 1.15 s at a median ready working set of 389.6 MiB. The warm short, medium and long medians were 0.69, 3.72 and 12.14 s. The same-machine POC 05 control took 1.13 s to ready at 387.0 MiB and synthesized in 0.69, 3.73 and 12.14 s. The published POC 05 baseline was 1.18 s and 386.2 MiB at readiness, with warm medians of 0.72, 3.95 and 12.83 s. The paired run showed no material synthesis regression. POC 06 increased median peak working set by 10.9 MiB in that workload.

All four profiles passed the benchmark queue and cancellation checks. Balanced consumed 1.81 logical CPU equivalents in the long workload and no measurable CPU in the short idle sample after rendering. The [benchmark report](../benchmarks/2026-12-06-kokoro-native-runtime-qualification.md) records the startup and latency distributions, real-time factors, memory, shutdown, and repeated host measurements.

**Recommended general-purpose profile is Balanced.** It delivered 15 WAVs per 45-second host window with a median 432 skipped slots, compared with 394 skips and 15 WAVs for the POC 05 rerun. The ranges overlapped and their p95 host lateness differed by 0.20 ms. Low Impact had the lowest median skipped count, a wider range, and lower throughput. Performance delivered 16 WAVs and skipped a median 595 slots. The smaller worker CPU and contention measured with Balanced justify it as a starting point for interactive hosts.

## 9. Security and dependency assessment

The shipped runtime pack is .NET 10.0.15, the latest servicing patch shown for .NET 10 at review. The SDK pin remains 10.0.201. NuGet's transitive advisory check for the pinned project returned no matching advisories after the permitted audit connection. The native ONNX binary and linguistic table checks are independent of NuGet. ONNX Runtime 1.23.0 is retained for local parity. Newer NuGet builds exist, and the advertised source commits for 1.23.0 and 1.32.0 returned HTTP 404. A verified source route, serviced binary and repeat qualification remain release gates. [Microsoft servicing notes](https://devblogs.microsoft.com/dotnet/dotnet-and-dotnet-framework-november-2026-servicing-updates/), [ONNX Runtime packages](https://www.nuget.org/packages/Microsoft.ML.OnnxRuntime/).

The host controls model paths, manifest, dictionary and process environment. Use trusted local files and prevent modification by less-privileged users. The worker bounds request lines, text, segments, waiting jobs, speed, pauses, fades and dictionary parsing. It verifies assets and rejects traversal and reparse points within manifest entries. The packaging verifier independently validates the ZIP and every installed file. Native dependencies loaded from the expected app-local directory. Model startup hashes establish integrity relative to the supplied manifest. Use an authenticated delivery channel and keep the installed manifest and dependencies protected.

## 10. Clean-machine validation

The Windows PowerShell helper and Python isolation harness exercised an ordinary non-admin token, a read-only install location with spaces and Unicode, a separate working directory, and a System32-only PATH. They verified all 28 voice IDs and synthesized a WAV with each one. The checks also covered startup error handling, dictionary use, queued and active cancellation, graceful shutdown, restart, and EOF handling. The development sandbox could not connect to NuGet without explicit network access, and worker TCP/UDP snapshots at readiness and after synthesis were empty. Endpoint snapshots can miss transient attempts.

The hypervisor inventory returned access denied both inside the development sandbox and on the authorized host query. Windows Sandbox was unavailable. The host has developer dependencies. The [clean-machine procedure](../architecture/windows-distribution.md#validate-in-a-clean-vm) is ready to run on a disconnected Windows x64 VM. Full clean-machine acceptance is outstanding.

## 11. Distribution contents and size

Two independent rebuilds produced 362,912,604-byte ZIPs (346.10 MiB) and 447,272,424-byte extracted folders (426.55 MiB) with 252 checked files plus the inventory. Both ZIPs have SHA-256 `111005f3d15a395b7bf9b3d50f9b4491a2f0999319bab787d36dd7aa911067e2`. The increases over POC 05 are 13,759 ZIP bytes and 36,196 extracted bytes. Differences include the worker changes and added integration materials. The archive contains no Python artifacts. Both package verifications matched the ZIP members to the extracted file inventory.

The local candidate is `output/distribution/poc-06/commentary-lab-win-x64-dotnet.zip`. Its extracted directory and SHA-256 sidecar are adjacent. The second build is under `output/distribution/reproduction/poc-06/`. Both builds used Python 3.10.6 and zlib 1.2.12. The SDK includes the source checkout's Git revision in assembly metadata, so a different HEAD can change the archive hash even when source text matches. SDK and Deflate versions can also affect hashes.

## 12. Stability and regression results

The Balanced worker ran 3,600.083 seconds with the example dictionary. It completed 515 of 531 synthesis submissions, with ten expected cancellations, six expected rejections, and zero unexpected failures. Peak working set was 1,519.04 MiB. Resident memory grew 67.34 MiB from the midpoint to the final checkpoint. Graceful shutdown took 0.077 s. The [benchmark report](../benchmarks/2026-12-06-kokoro-native-runtime-qualification.md#sustained-operation) records the memory trajectory, latency percentiles, CPU usage, and cancellation timings.

The C# unit tests run offline with no native assets. The Python reference passed its unit and extracted-runtime checks. Both archive builds, the listening run, and the sustained run used the same worker DLL SHA-256 `bf88a5b66c702c5283e454c0bc9497250929934b433d918487a13e505745b8db`. The two inventories differed only in integration documents and manifest metadata.

### Commands and outcomes

The commands use `.\.venv\Scripts\python.exe` as `python`. `$candidate` and `$baseline` are the directories in the [benchmark reproduction](../benchmarks/2026-12-06-kokoro-native-runtime-qualification.md#reproduce). `$reference` is `output/distribution/commentary-lab-win-x64-poc04-final` and `$dictionary` is `examples/runtime-csharp/pronunciations.json`.

| Command or procedure | Result |
|---|---|
| `python scripts/download_kokoro.py --verify-only` | All 30 model assets verified. |
| The two `scripts.build_dotnet_runtime build` and `verify` calls in the [build procedure](../architecture/windows-distribution.md#reproduce-the-build) | Both ZIP and file inventories passed. The compiler rebuilt for each archive from the same pinned inputs. |
| From `src/runtime-dotnet`, `dotnet list CommentaryWorker.csproj package --vulnerable --include-transitive --source https://api.nuget.org/v3/index.json` | Offline attempt failed with NU1900. Explicitly network-enabled retry reported no matching NuGet advisories. |
| `dotnet nuget verify --all` on the four pinned NuGet payloads, `Get-AuthenticodeSignature output/poc-03-inputs/vc_redist.x64.exe`, and `Get-FileHash output/poc-03-inputs/uccharan-c-1.2.1-windows-x64.zip` | All four NuGet signatures verified. The CRT installer had a valid Microsoft signature and the uccharan ZIP matched the official GitHub release digest. |
| `python -m unittest discover -s tests -v`, `python -m pip check`, `python -m compileall -q src scripts tests` | 20 unit tests, dependency check, and syntax validation passed. |
| From `src/runtime-dotnet`, `dotnet run --project ../../tests/runtime-dotnet/RuntimeTests.csproj --no-restore` | Eight offline tests passed. The first compile caught an incorrect parameter name in the new bounded reader. |
| `python -m scripts.validate_runtime --archive "$candidate.zip" --output output/benchmarks/poc-06/isolation.json --pronunciation-dictionary $dictionary --worker-arg=--cpu-profile --worker-arg=balanced` | Passed. Missing and corrupted model, malformed input, missing, malformed, oversized and unsupported dictionaries, UTF-8/CRLF, phoneme replay, FIFO shutdown, and startup disconnection covered. The first disconnection check assumed exit code 1. The Windows pipe closed with status 0 and no surviving child. |
| `python -m scripts.validate_runtime --archive "$reference.zip" --output output/benchmarks/poc-06/isolation-python-regression.json` | The Python reference passed with its private interpreter, app-local CRT, and network audit hook. |
| `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File scripts/Test-DotNetRuntime.ps1 -Bundle $candidate -PronunciationDictionary $dictionary`, repeated with `-RequireReadOnly` under the guide's isolated ACL and paths | Four primary/secondary voices, nine app-local modules, configured pronunciation, malformed request, saturation, both cancellations, restart and disconnection checks passed. An initial parse error in the expanded script was corrected. The first isolated helper launch was denied from the system temp cwd. Running the helper from the workspace with a separate child temp directory passed. |
| `dotnet build examples/runtime-csharp/RuntimeExample.csproj --nologo -p:NuGetAudit=false` and `dotnet run --no-build --project examples/runtime-csharp/RuntimeExample.csproj -- $candidate output/audio/poc-06-csharp.wav $dictionary` | Built with zero warnings and errors. The candidate returned 230,444 WAV bytes. The two-argument launch against `$reference` returned 134,444 WAV bytes. Both queued and cancelled requests and reported 28 voices. |
| `python -m scripts.dotnet_review samples --dotnet-bundle $candidate --baseline-dotnet-bundle $baseline --pronunciation-dictionary $dictionary --output output/audio/poc-06` and `python -m scripts.dotnet_review verify --output output/audio/poc-06` | The corpus used a preliminary bundle with the same worker and asset hashes as `$candidate`. The run initially found the old POC 04 default reference lacked the CPU-profile flag. The final-reference run verified 364 WAVs and both pages. Windows SoundPlayer loaded every WAV. |
| `python -m scripts.dotnet_review controls --dotnet-bundle $candidate --output output/audio/poc-06` | Rate, pause, and fade checks passed for all four voices. |
| The 3,600-second `scripts.runtime_stability` command from the [benchmark reproduction](../benchmarks/2026-12-06-kokoro-native-runtime-qualification.md#reproduce) | Passed with 500 paced requests and 15 additional FIFO completions. The run used `output/distribution/poc-06-probe/commentary-lab-win-x64-dotnet`, whose executable, runtime libraries and model assets matched the final candidate. |
| The `scripts.benchmark_dotnet_runtime` command from the [benchmark reproduction](../benchmarks/2026-12-06-kokoro-native-runtime-qualification.md#reproduce) | Completed all 15 process trials and 18 host windows. The raw comparison includes measured short, medium and long requests, queue timings, and per-slot host data. |
| `Get-VM`, `Test-Path "$env:SystemRoot/System32/WindowsSandbox.exe"`, and `curl.exe -IsS --max-time 10 https://api.nuget.org/v3/index.json` from the default sandbox | VM inventory access denied, Windows Sandbox absent, outbound HTTPS connection failed. |
| `git diff --check`, `git status --short --branch`, and the local Markdown target check | Whitespace and links in the 12 changed Markdown files passed. Status contained the intended source and documentation changes. Generated artifacts stayed in ignored output directories. |

## 13. Integration contract

Use the [protocol contract](../architecture/runtime-protocol.md), [distribution layout](../architecture/windows-distribution.md), and [C# example](../../examples/runtime-csharp/README.md). The host awaits protocol v1 `ready`, sends bounded requests with unique IDs, and continuously drains the child's pipes. Queued cancellation removes an item immediately. Active cancellation waits for the current native call to finish. Keep synthesis waits and audio decoding off the main and audio callback threads.

## 14. Known limitations

- Text is English with US and British pronunciation. Date order, homograph ambiguity, and unfamiliar names may still need caller-supplied readings. The override mechanism affects context around term boundaries.
- Requests return a complete mono 24 kHz PCM16 WAV. ONNX calls are cooperative at chunk boundaries, with one active job and a four-item waiting queue. Host measurements use a synthetic workload.
- Local isolation proves the measured app-local behavior with the installed Windows image. Full-device clean validation and subjective listening are separate gates.

## 15. Outstanding acceptance gates

1. Establish redistribution rights and a defensible sources and notices inventory for the exact distributed third-party assets. Requalify a sourced, serviced ONNX Runtime candidate before public release.
2. Record a successful disconnected, read-only clean Windows x64 VM run using the documented procedure.
3. Obtain subjective maintainer listening approval of the four priority voices and name variants.

The recommended next step is to review the blind corpus, run the clean-machine procedure, and close the upstream licensing and servicing evidence gaps before distributing any archive.

## 16. Final qualification decision

**CONDITIONAL GO.** The local candidate is suitable for technical integration using the documented process contract and the Balanced starting profile. Public or commercial redistribution must wait until the acceptance gates above have been satisfied.
