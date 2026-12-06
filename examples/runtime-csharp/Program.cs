// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Diagnostics;
using System.Text;
using System.Text.Json;

if (args.Length != 2)
{
    Console.Error.WriteLine("Usage: RuntimeExample <extracted runtime directory> <output.wav>");
    return 2;
}

string root = Path.GetFullPath(args[0]);
string nativeWorker = Path.Combine(root, "CommentaryWorker.exe");
bool useNative = File.Exists(nativeWorker);
var start = new ProcessStartInfo(useNative ? nativeWorker : Path.Combine(root, "python", "python.exe"))
{
    UseShellExecute = false,
    CreateNoWindow = true,
    RedirectStandardInput = true,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
    StandardInputEncoding = new UTF8Encoding(false),
    StandardOutputEncoding = Encoding.UTF8,
    StandardErrorEncoding = Encoding.UTF8,
};
if (!useNative)
{
    start.ArgumentList.Add("-B");
    start.ArgumentList.Add(Path.Combine(root, "worker.py"));
}
using var worker = new Process { StartInfo = start };
using var requestDeadline = new CancellationTokenSource(TimeSpan.FromMinutes(2));
var ct = requestDeadline.Token;
Task? diagnostics = null;
bool started = false;
try
{
    started = worker.Start();
    diagnostics = worker.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError());
    await ExpectAsync("starting", null, ct);
    JsonElement ready = await ExpectAsync("ready", null, ct);
    if (ready.GetProperty("protocol").GetInt32() != 1)
        throw new InvalidDataException("This example requires protocol version 1.");
    Console.WriteLine($"Ready. Runtime {ready.GetProperty("version").GetString()}.");

    await SendAsync(new { op = "voices", id = "voices-1" }, ct);
    var voices = (await ExpectAsync("voices", "voices-1", ct)).GetProperty("voices");
    Console.WriteLine("Voices: " + string.Join(", ", voices.EnumerateArray().Select(v => v.GetString())));
    string voice = voices.EnumerateArray().Select(v => v.GetString())
        .FirstOrDefault(name => name == "am_michael") ?? voices[0].GetString()!;

    await SendAsync(new { op = "synthesize", id = "speech-1", voice, profile = "conversational",
                          text = "Welcome to The Commentary Lab." }, ct);
    await ExpectAsync("accepted", "speech-1", ct);
    Task<JsonElement> completion = ExpectAsync("completed", "speech-1", ct);
    Console.WriteLine("The request is queued. A host can continue other work while awaiting audio.");
    JsonElement result = await completion;
    byte[] wav = Convert.FromBase64String(result.GetProperty("wav_base64").GetString()!);
    string output = Path.GetFullPath(args[1]);
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);
    await File.WriteAllBytesAsync(output, wav, ct);
    Console.WriteLine($"Received {wav.Length} WAV bytes.");

    await SendAsync(new { op = "shutdown", id = "stop-1" }, ct);
    await ExpectAsync("shutting_down", "stop-1", ct);
    await ExpectAsync("stopped", "stop-1", ct);
    await worker.WaitForExitAsync(ct);
    return worker.ExitCode;
}
catch (Exception error) when (error is IOException or InvalidDataException or InvalidOperationException or
                              System.ComponentModel.Win32Exception or JsonException or
                              OperationCanceledException or FormatException)
{
    Console.Error.WriteLine($"Runtime example failed. {error.Message}");
    return 1;
}
finally
{
    if (started && !worker.HasExited)
    {
        try { worker.StandardInput.Close(); } catch (IOException) { }
        using var drainDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        try
        {
            await worker.StandardOutput.ReadToEndAsync(drainDeadline.Token);
            await worker.WaitForExitAsync(drainDeadline.Token);
        }
        catch (OperationCanceledException)
        {
            if (!worker.HasExited)
                worker.Kill();
            await worker.WaitForExitAsync();
        }
    }
    if (diagnostics is not null)
        await diagnostics;
}

async Task SendAsync(object message, CancellationToken token)
{
    await worker.StandardInput.WriteLineAsync(JsonSerializer.Serialize(message).AsMemory(), token);
    await worker.StandardInput.FlushAsync(token);
}

async Task<JsonElement> ExpectAsync(string expected, string? id, CancellationToken token)
{
    string line = await worker.StandardOutput.ReadLineAsync(token)
        ?? throw new IOException("The worker exited before sending the expected response.");
    using var document = JsonDocument.Parse(line);
    JsonElement reply = document.RootElement;
    string? kind = reply.GetProperty("event").GetString();
    if (kind == "error")
        throw new IOException($"{reply.GetProperty("code").GetString()}: {reply.GetProperty("message").GetString()}");
    if (kind != expected || reply.GetProperty("id").GetString() != id)
        throw new InvalidDataException($"Expected {expected} for {id}, received {kind}.");
    return reply.Clone();
}
