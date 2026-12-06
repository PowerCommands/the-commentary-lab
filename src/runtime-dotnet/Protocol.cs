// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Text;
using System.Text.Json;
using System.Reflection;

namespace CommentaryLab.Runtime;

internal sealed class Protocol(Stream output)
{
    private static readonly string Version = typeof(Protocol).Assembly
        .GetCustomAttribute<AssemblyInformationalVersionAttribute>()!.InformationalVersion.Split('+')[0];
    private const int ProtocolVersion = 1;
    internal const int MaxLine = 64 * 1024;
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);

    public static Dictionary<string, object?> VersionFields() => new()
    {
        ["version"] = Version, ["protocol"] = ProtocolVersion,
    };

    public void Send(string kind, string? id, Dictionary<string, object?>? fields = null)
    {
        using (var json = new Utf8JsonWriter(output))
        {
            json.WriteStartObject();
            json.WriteString("event", kind);
            json.WriteString("id", id);
            if (fields is not null)
                foreach (var (key, value) in fields)
                {
                    json.WritePropertyName(key);
                    if (key == "wav_base64" && value is byte[] wav)
                        WriteAudio(json, wav);
                    else
                        JsonSerializer.Serialize(json, value);
                }
            json.WriteEndObject();
        }
        output.WriteByte((byte)'\n');
        output.Flush();
    }

    private static void WriteAudio(Utf8JsonWriter json, ReadOnlySpan<byte> audio)
    {
        // Limit temporary Base64 output memory regardless of WAV duration.
        const int chunkBytes = 24 * 1024;
        while (audio.Length > chunkBytes)
        {
            json.WriteBase64StringSegment(audio[..chunkBytes], isFinalSegment: false);
            json.Flush();
            audio = audio[chunkBytes..];
        }
        json.WriteBase64StringSegment(audio, isFinalSegment: true);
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
