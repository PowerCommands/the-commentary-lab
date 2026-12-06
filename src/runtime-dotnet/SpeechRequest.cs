// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Text;
using System.Text.Json;

namespace CommentaryLab.Runtime;

internal sealed record SpeechSegment(string? Text, string[]? Chunks, float Speed, int PauseMs);

internal sealed record SpeechRequest(string Voice, SpeechSegment[] Segments, int FadeMs, bool IncludePhonemes)
{
    private static readonly Dictionary<string, (float Speed, int FadeMs)> Presets = new(StringComparer.Ordinal)
    {
        ["neutral"] = (1, 0),
        ["conversational"] = (0.98f, 0),
        ["excited"] = (1.05f, 0),
        ["dramatic"] = (0.94f, 5),
        ["urgent"] = (1.09f, 5),
        ["disappointed"] = (0.95f, 0),
        ["analytical"] = (0.98f, 0),
    };

    public static IEnumerable<string> Profiles => Presets.Keys;

    public static SpeechRequest Parse(Dictionary<string, JsonElement> fields, string[] voices)
    {
        if (fields.Keys.Any(key => key is not ("voice" or "text" or "segments" or "profile" or
                "speed" or "fade_ms" or "include_phonemes" or "phoneme_chunks")))
            throw new ArgumentException("Synthesis request contains unsupported fields.");
        string? voice = Protocol.String(fields.GetValueOrDefault("voice"));
        if (voice is null || !voices.Contains(voice, StringComparer.Ordinal))
            throw new ArgumentException("Select an installed voice from the voices response.");
        string? profile = fields.TryGetValue("profile", out JsonElement name) ? Protocol.String(name) : "neutral";
        if (profile is null || !Presets.TryGetValue(profile, out var preset))
            throw new ArgumentException("Select a supported expression profile.");

        float speed = fields.TryGetValue("speed", out JsonElement rate) ? Speed(rate) : preset.Speed;
        int fade = Milliseconds(fields.GetValueOrDefault("fade_ms"), preset.FadeMs, 100, "Join fade");
        JsonElement include = fields.GetValueOrDefault("include_phonemes");
        if (include.ValueKind is not (JsonValueKind.Undefined or JsonValueKind.False or JsonValueKind.True))
            throw new ArgumentException("include_phonemes must be true or false.");

        if (fields.Keys.Count(key => key is "text" or "segments" or "phoneme_chunks") != 1)
            throw new ArgumentException("Provide text, segments or phoneme_chunks.");
        SpeechSegment[] segments;
        if (fields.TryGetValue("segments", out JsonElement list))
        {
            if (list.ValueKind != JsonValueKind.Array || list.GetArrayLength() is < 1 or > 32)
                throw new ArgumentException("Provide between 1 and 32 segments.");
            segments = list.EnumerateArray().Select(part => ParseSegment(part, speed)).ToArray();
        }
        else
        {
            segments = [ParseContent(fields, speed, 0)];
        }

        if (segments[^1].PauseMs != 0)
            throw new ArgumentException("A segment pause must precede another speech segment.");
        if (segments.Sum(part => part.Text?.EnumerateRunes().Count() ?? part.Chunks!.Sum(chunk => chunk.Length)) > 4_000)
            throw new ArgumentException("Request text or phonemes must contain at most 4000 characters.");
        return new SpeechRequest(voice, segments, fade, include.ValueKind == JsonValueKind.True);
    }

    private static SpeechSegment ParseSegment(JsonElement part, float speed)
    {
        if (part.ValueKind != JsonValueKind.Object)
            throw new ArgumentException("Each segment supports text, phoneme_chunks, speed and pause_after_ms.");
        var fields = Protocol.Fields(part);
        if (fields.Keys.Any(key => key is not ("text" or "phoneme_chunks" or "speed" or "pause_after_ms")))
            throw new ArgumentException("Each segment supports text, phoneme_chunks, speed and pause_after_ms.");
        JsonElement rate = fields.GetValueOrDefault("speed");
        if (rate.ValueKind is not (JsonValueKind.Null or JsonValueKind.Undefined))
            speed = Speed(rate);
        return ParseContent(fields, speed,
            Milliseconds(fields.GetValueOrDefault("pause_after_ms"), 0, 10_000, "Segment pause"));
    }

    private static SpeechSegment ParseContent(Dictionary<string, JsonElement> fields, float speed, int pause)
    {
        if (fields.TryGetValue("phoneme_chunks", out JsonElement input))
        {
            if (fields.ContainsKey("text") || input.ValueKind != JsonValueKind.Array ||
                input.GetArrayLength() is < 1 or > 32)
                throw new ArgumentException("Provide between 1 and 32 phoneme chunks in place of text.");
            return new SpeechSegment(null, input.EnumerateArray().Select(SpokenText).ToArray(), speed, pause);
        }
        return new SpeechSegment(SpokenText(fields.GetValueOrDefault("text")), null, speed, pause);
    }

    private static string SpokenText(JsonElement value)
    {
        string? text = Protocol.String(value);
        if (string.IsNullOrWhiteSpace(text) || text.Contains('\0'))
            throw new ArgumentException("A speech segment must have non-empty text without NUL characters.");
        return text;
    }

    private static float Speed(JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.Number || !value.TryGetDouble(out double n) || n is < 0.5 or > 2.0)
            throw new ArgumentException("Speech speed must be between 0.5 and 2.0.");
        return (float)n;
    }

    private static int Milliseconds(JsonElement value, int fallback, int maximum, string name)
    {
        if (value.ValueKind == JsonValueKind.Undefined)
            return fallback;
        if (value.ValueKind != JsonValueKind.Number || !value.TryGetInt32(out int n) || n < 0 || n > maximum)
            throw new ArgumentException($"{name} must be a whole number from 0 to {maximum} ms.");
        return n;
    }
}
