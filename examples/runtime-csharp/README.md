# C# worker host example

Build the example with the .NET 8 SDK or a compatible later SDK. The native worker itself runs from its self-contained Windows x64 folder.

```powershell
$runtime = 'output/distribution/poc-06/commentary-lab-win-x64-dotnet'
$dictionary = 'examples/runtime-csharp/pronunciations.json'
dotnet run --project examples/runtime-csharp/RuntimeExample.csproj -- $runtime output/audio/poc-06-csharp.wav $dictionary
```

Omit the dictionary argument to use either the native or Python reference bundle with the original two-argument command. The sample starts the process asynchronously, verifies protocol v1 readiness, and discovers installed voices. It sends three speech jobs and cancels the last one if it is still pending. It correlates interleaved replies, writes the first complete WAV, and requests graceful shutdown. The worker may reply `not_pending` if a job already finished.

Use the [protocol contract](../../docs/architecture/runtime-protocol.md) for per-operation deadlines, error handling, audio decoding, and restart handling. A real-time integration should keep startup, response processing, speech synthesis waits, and WAV handling off its main and audio callback threads.
