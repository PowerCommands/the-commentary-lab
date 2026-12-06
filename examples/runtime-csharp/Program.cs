// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Threading.Channels;

if (args.Length is < 2 or > 3)
{
    Console.Error.WriteLine("Usage: RuntimeExample <extracted runtime directory> <output.wav> [pronunciations.json]");
    return 2;
}

string root = Path.GetFullPath(args[0]);
string nativeWorker = Path.Combine(root, "CommentaryWorker.exe");
bool useNative = File.Exists(nativeWorker);
var start = new ProcessStartInfo(useNative ? nativeWorker : Path.Combine(root, "python", "python.exe"))
{
    WorkingDirectory = Path.GetTempPath(),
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
    if (args.Length == 3)
    {
        Console.Error.WriteLine("The sample pronunciation dictionary requires the native .NET worker.");
        return 2;
    }
    start.ArgumentList.Add("-B");
    start.ArgumentList.Add(Path.Combine(root, "worker.py"));
}
else
{
    start.ArgumentList.Add("--cpu-profile");
    start.ArgumentList.Add("balanced");
    if (args.Length == 3)
    {
        start.ArgumentList.Add("--pronunciation-dictionary");
        start.ArgumentList.Add(Path.GetFullPath(args[2]));
    }
}
using var worker = new Process { StartInfo = start };
// This demo submits three jobs and keeps the response pump running through exit.
var responses = Channel.CreateUnbounded<string>(new() { SingleWriter = true, SingleReader = true });
Task? diagnostics = null;
Task? stdout = null;
bool started = false;
try
{
    using var startupDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
    started = await Task.Run(worker.Start, startupDeadline.Token);
    diagnostics = worker.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError());
    stdout = Task.Run(PumpResponsesAsync);
    await ExpectAsync("starting", null, startupDeadline.Token);
    JsonElement ready = await ExpectAsync("ready", null, startupDeadline.Token);
    if (ready.GetProperty("protocol").GetInt32() != 1)
        throw new InvalidDataException("This example requires protocol version 1.");
    if (ready.GetProperty("sample_rate").GetInt32() != 24000)
        throw new InvalidDataException("Expected 24 kHz audio from the worker.");
    Console.WriteLine($"Ready. Runtime {ready.GetProperty("version").GetString()}.");

    using var requestDeadline = new CancellationTokenSource(TimeSpan.FromMinutes(2));
    var ct = requestDeadline.Token;
    await SendAsync(new { op = "voices", id = "voices-1" }, ct);
    var voices = (await ExpectAsync("voices", "voices-1", ct)).GetProperty("voices");
    Console.WriteLine("Voices: " + string.Join(", ", voices.EnumerateArray().Select(v => v.GetString())));
    string voice = voices.EnumerateArray().Select(v => v.GetString())
        .FirstOrDefault(name => name == "am_michael") ?? voices[0].GetString()!;

    string first = args.Length == 3 ? "Welcome to The Commentary Lab. Nguyen is joining us from Worcester."
        : "Welcome to The Commentary Lab.";
    await SendAsync(new { op = "synthesize", id = "speech-1", voice, profile = "conversational", text = first }, ct);
    await SendAsync(new { op = "synthesize", id = "speech-2", voice, text = "The next item is ready." }, ct);
    await SendAsync(new { op = "synthesize", id = "speech-3", voice, text = "This item was superseded." }, ct);
    await SendAsync(new { op = "cancel", id = "cancel-3", target = "speech-3" }, ct);
    Console.WriteLine("Requests sent. The host can continue other work while awaiting audio.");
    byte[] wav = await CollectSpeechAsync(ct);
    string output = Path.GetFullPath(args[1]);
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);
    await File.WriteAllBytesAsync(output, wav, ct);
    Console.WriteLine($"Received {wav.Length} WAV bytes.");

    using var shutdownDeadline = new CancellationTokenSource(TimeSpan.FromSeconds(20));
    var stop = shutdownDeadline.Token;
    await SendAsync(new { op = "shutdown", id = "stop-1" }, stop);
    await ExpectAsync("shutting_down", "stop-1", stop);
    await ExpectAsync("stopped", "stop-1", stop);
    await worker.WaitForExitAsync(stop);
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
    if (stdout is not null)
        await stdout;
}

async Task PumpResponsesAsync()
{
    try
    {
        while (await worker.StandardOutput.ReadLineAsync().ConfigureAwait(false) is { } line)
            responses.Writer.TryWrite(line);
        responses.Writer.Complete();
    }
    catch (IOException error)
    {
        responses.Writer.Complete(error);
    }
}

async Task SendAsync(object message, CancellationToken token)
{
    await worker.StandardInput.WriteLineAsync(JsonSerializer.Serialize(message).AsMemory(), token);
    await worker.StandardInput.FlushAsync(token);
}

async Task<JsonElement> ExpectAsync(string expected, string? id, CancellationToken token)
{
    JsonElement reply = await ReadAsync(token);
    string? kind = reply.GetProperty("event").GetString();
    if (kind == "error")
        throw WorkerError(reply);
    if (kind != expected || reply.GetProperty("id").GetString() != id)
        throw new InvalidDataException($"Expected {expected} for {id}, received {kind}.");
    return reply;
}

async Task<JsonElement> ReadAsync(CancellationToken token)
{
    string line;
    try
    {
        line = await responses.Reader.ReadAsync(token);
    }
    catch (ChannelClosedException error)
    {
        throw new IOException("The worker exited or closed its response pipe before replying.", error);
    }
    using var document = JsonDocument.Parse(line);
    return document.RootElement.Clone();
}

async Task<byte[]> CollectSpeechAsync(CancellationToken token)
{
    var pending = new HashSet<string>(StringComparer.Ordinal) { "speech-1", "speech-2", "speech-3" };
    bool cancelAnswered = false;
    byte[]? firstWav = null;
    while (pending.Count > 0 || !cancelAnswered)
    {
        JsonElement reply = await ReadAsync(token);
        string? kind = reply.GetProperty("event").GetString();
        string id = reply.GetProperty("id").GetString() ?? "";
        if (id == "cancel-3" && (kind == "cancelling" ||
            (kind == "error" && reply.GetProperty("code").GetString() == "not_pending")))
        {
            cancelAnswered = true;
            Console.WriteLine(kind == "cancelling" ? $"Cancelling {reply.GetProperty("state").GetString()} request."
                : "The superseded request finished before cancellation.");
            continue;
        }
        if (kind == "error")
            throw WorkerError(reply);
        if (!pending.Contains(id))
            throw new InvalidDataException($"Unexpected response for {id}.");
        if (kind == "accepted")
            continue;
        if (kind == "completed" && id == "speech-1")
            firstWav = Convert.FromBase64String(reply.GetProperty("wav_base64").GetString()!);
        if (kind is not ("completed" or "cancelled"))
            throw new InvalidDataException($"Unexpected {kind} for {id}.");
        pending.Remove(id);
    }
    return firstWav ?? throw new InvalidDataException("The first request did not deliver audio.");
}

static IOException WorkerError(JsonElement reply) =>
    new($"{reply.GetProperty("code").GetString()}: {reply.GetProperty("message").GetString()}");
