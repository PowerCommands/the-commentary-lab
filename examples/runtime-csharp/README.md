# C# worker host example

Build the example with the .NET 8 SDK or a compatible later SDK. The native worker itself runs from its self-contained Windows x64 folder.

```powershell
$runtime = 'output/distribution/poc-07/commentary-lab-0.1.0-poc.7.1-win-x64-internal'
$dictionary = 'examples/runtime-csharp/pronunciations.json'
dotnet run --project examples/runtime-csharp/RuntimeExample.csproj -- $runtime output/audio/poc-07-csharp.wav $dictionary
```

Omit the dictionary argument to use either the native or Python reference bundle with the original two-argument command. The sample launches the native worker with Balanced and a separate temporary working directory. It continuously drains both output streams, verifies protocol v1 and 24 kHz readiness, and discovers installed voices. It sends three speech jobs and cancels the last one if it is still pending. It correlates interleaved replies, writes the first complete WAV, and requests graceful shutdown. The worker may reply `not_pending` if a job already finished.

Use the [protocol contract](../../docs/architecture/runtime-protocol.md) and [application and Unity guide](../../docs/architecture/windows-host-integration.md) for deadlines, backpressure, decoding and restart handling. Keep startup, response processing, synthesis waits and WAV handling off an application's main and audio callback threads.
