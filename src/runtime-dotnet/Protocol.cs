// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Text;
using System.Text.Json;

namespace CommentaryLab.Runtime;

internal sealed class Protocol(Stream output)
{
    private const string Version = "0.1.0.dev0";
    private const int ProtocolVersion = 1;
    internal const int MaxLine = 64 * 1024;
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);

    public static Dictionary<string, object?> VersionFields() => new()
    {
        ["version"] = Version, ["protocol"] = ProtocolVersion,
    };

    public void Send(string kind, string? id, Dictionary<string, object?>? fields = null)
    {
        var reply = new Dictionary<string, object?> { ["event"] = kind, ["id"] = id };
        if (fields is not null)
            foreach (var (key, value) in fields)
                reply.Add(key, value);
        JsonSerializer.Serialize(output, reply);
        output.WriteByte((byte)'\n');
        output.Flush();
    }

    public void Error(string? id, string code, string message) =>
        Send("error", id, new() { ["code"] = code, ["message"] = message });

    public static int ReadLine(Stream source, byte[] buffer)
    {
        int length = 0;
        int next;
        while ((next = source.ReadByte()) != -1)
        {
            if (length < buffer.Length)
                buffer[length++] = (byte)next;
            else
                length = buffer.Length + 1;
            if (next == '\n')
                break;
        }
        return length;
    }

    public static JsonDocument Parse(ReadOnlyMemory<byte> line)
    {
        // JsonDocument defers decoding string values, so reject invalid UTF-8 before dispatch.
        StrictUtf8.GetCharCount(line.Span);
        var doc = JsonDocument.Parse(line);
        if (doc.RootElement.ValueKind == JsonValueKind.Object)
            return doc;
        doc.Dispose();
        throw new JsonException("Expected a JSON object.");
    }

    public static Dictionary<string, JsonElement> Fields(JsonElement element)
    {
        var fields = new Dictionary<string, JsonElement>(StringComparer.Ordinal);
        foreach (var property in element.EnumerateObject())
            fields[property.Name] = property.Value;
        return fields;
    }

    public static string? String(JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.String)
            return null;
        try { return value.GetString(); }
        catch (InvalidOperationException) { return null; }
    }
}
