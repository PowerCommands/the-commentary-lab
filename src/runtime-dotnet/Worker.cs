// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace CommentaryLab.Runtime;

internal sealed class Worker(string[] voices,
    Func<SpeechRequest, CancellationToken, Dictionary<string, object?>> render, Protocol protocol,
    bool memoryDiagnostics = false)
{
    public const int QueueCapacity = 4;
    private static readonly Regex RequestId = new(@"\A[A-Za-z0-9._-]{1,64}\z");
    private readonly object gate = new();
    private readonly LinkedList<Job> pending = new();
    private Job? active;
    private bool closing;
    private bool outputFailed;

    private sealed record Job(string Id, SpeechRequest Request)
    {
        public CancellationTokenSource Cancellation { get; } = new();
    }

    public void Serve(Stream input)
    {
        string? shutdown = null;
        // A host can drop stdout while leaving stdin open. Let the process exit
        // after synthesis has unwound even if a command read remains blocked.
        var commands = new Thread(() => shutdown = ReadCommands(input))
            { Name = "commands", IsBackground = true };
        commands.Start();
        RenderQueue();
        if (outputFailed)
            throw new IOException("The host disconnected from the worker pipes.");
        commands.Join();
        if (shutdown is not null)
            protocol.Send("stopped", shutdown);
    }

    private string? ReadCommands(Stream input)
    {
        string? shutdown = null;
        var bytes = new byte[Protocol.MaxLine];
        using var buffered = new BufferedStream(input, 4096);
        try
        {
            int length;
            while ((length = Protocol.ReadLine(buffered, bytes)) > 0)
            {
                lock (gate)
                {
                    if (outputFailed)
                        break;
                    if (length > bytes.Length)
                    {
                        protocol.Error(null, "line_too_large", "Request line exceeds 64 KiB.");
                        continue;
                    }
                    Dictionary<string, JsonElement> fields;
                    try
                    {
                        using var request = Protocol.Parse(bytes.AsMemory(0, length));
                        fields = Protocol.Fields(request.RootElement.Clone());
                    }
                    catch (Exception error) when (error is JsonException or DecoderFallbackException or InvalidOperationException)
                    {
                        protocol.Error(null, "invalid_json", "Expected one UTF-8 JSON object.");
                        continue;
                    }
                    shutdown = Dispatch(fields);
                    if (shutdown is not null)
                        break;
                }
            }
        }
        catch (IOException)
        {
            lock (gate)
                FailOutput();
        }
        finally
        {
            lock (gate)
            {
                closing = true;
                Monitor.Pulse(gate);
            }
        }
        return shutdown;
    }

    private string? Dispatch(Dictionary<string, JsonElement> fields)
    {
        fields.Remove("id", out var idValue);
        fields.Remove("op", out var opValue);
        string? id = Protocol.String(idValue);
        if (id is null || !RequestId.IsMatch(id))
        {
            protocol.Error(null, "invalid_request", "Provide a valid request id.");
            return null;
        }
        if (active?.Id == id || pending.Any(job => job.Id == id))
        {
            protocol.Error(null, "duplicate_id", "Request id is already active or queued.");
            return null;
        }

        switch (Protocol.String(opValue))
        {
            case "synthesize":
                Accept(id, fields);
                break;
            case "cancel" when fields.Count == 1 && fields.TryGetValue("target", out var target):
                Cancel(id, Protocol.String(target));
                break;
            case "health" when fields.Count == 0:
                var health = Protocol.VersionFields();
                health["ready"] = true;
                health["active"] = active is not null;
                health["queued"] = pending.Count;
                health["queue_capacity"] = QueueCapacity;
                if (memoryDiagnostics)
                {
                    var gc = GC.GetGCMemoryInfo();
                    health["memory"] = new Dictionary<string, long>
                    {
                        ["managed_bytes"] = GC.GetTotalMemory(forceFullCollection: false),
                        ["managed_heap_bytes_at_last_gc"] = gc.HeapSizeBytes,
                        ["managed_committed_bytes"] = gc.TotalCommittedBytes,
                        ["managed_fragmented_bytes_at_last_gc"] = gc.FragmentedBytes,
                        ["managed_allocated_bytes_total"] = GC.GetTotalAllocatedBytes(),
                        ["gen2_collections"] = GC.CollectionCount(2),
                    };
                }
                protocol.Send("health", id, health);
                break;
            case "voices" when fields.Count == 0:
                protocol.Send("voices", id, new() { ["voices"] = voices, ["profiles"] = SpeechRequest.Profiles });
                break;
            case "shutdown" when fields.Count == 0:
                protocol.Send("shutting_down", id);
                return id;
            default:
                protocol.Error(id, "invalid_request", "Unsupported operation or fields.");
                break;
        }
        return null;
    }

    private void Accept(string id, Dictionary<string, JsonElement> fields)
    {
        if (pending.Count >= QueueCapacity)
        {
            protocol.Error(id, "queue_full", "The synthesis queue is full. Retry later.");
            return;
        }
        SpeechRequest request;
        try { request = SpeechRequest.Parse(fields, voices); }
        catch (ArgumentException error)
        {
            protocol.Error(id, "invalid_request", error.Message);
            return;
        }
        pending.AddLast(new Job(id, request));
        protocol.Send("accepted", id);
        Monitor.Pulse(gate);
    }

    private void Cancel(string id, string? target)
    {
        Job? queued = pending.FirstOrDefault(job => job.Id == target);
        if (queued is not null)
        {
            pending.Remove(queued);
            queued.Cancellation.Dispose();
            protocol.Send("cancelling", id, new() { ["target"] = target, ["state"] = "queued" });
            protocol.Send("cancelled", target);
        }
        else if (active is not null && active.Id == target)
        {
            active.Cancellation.Cancel();
            protocol.Send("cancelling", id, new() { ["target"] = target, ["state"] = "active" });
        }
        else
        {
            protocol.Error(id, "not_pending", "There is no queued or active request for target.");
        }
    }

    private void RenderQueue()
    {
        while (true)
        {
            Job job;
            lock (gate)
            {
                while (pending.Count == 0 && !closing)
                    Monitor.Wait(gate);
                if (pending.First is null)
                    return;
                job = pending.First.Value;
                pending.RemoveFirst();
                active = job;
            }
            RenderJob(job);
        }
    }

    private void RenderJob(Job job)
    {
        Dictionary<string, object?>? result = null;
        string? code = null;
        string? message = null;
        try
        {
            result = render(job.Request, job.Cancellation.Token);
        }
        catch (OperationCanceledException) when (job.Cancellation.IsCancellationRequested)
        {
            // The terminal state is selected under the same lock as cancellation.
        }
        catch (SpeechTextException error)
        {
            (code, message) = ("invalid_text", error.Message);
        }
        catch (Exception error)
        {
            Console.Error.WriteLine($"Synthesis failed ({error.GetType().Name}).");
            (code, message) = ("synthesis_failed", "The local engine could not synthesize this request.");
        }

        lock (gate)
        {
            try
            {
                if (outputFailed)
                    return;
                if (job.Cancellation.IsCancellationRequested)
                    protocol.Send("cancelled", job.Id);
                else if (code is not null)
                    protocol.Error(job.Id, code, message!);
                else
                    protocol.Send("completed", job.Id, result);
            }
            catch (IOException)
            {
                FailOutput();
            }
            finally
            {
                job.Cancellation.Dispose();
                active = null;
            }
        }
    }

    private void FailOutput()
    {
        foreach (Job job in pending)
            job.Cancellation.Dispose();
        pending.Clear();
        active?.Cancellation.Cancel();
        closing = true;
        outputFailed = true;
    }
}
