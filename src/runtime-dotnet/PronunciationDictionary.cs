// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace CommentaryLab.Runtime;

/// <summary>Loads bounded Kokoro pronunciations and matches complete terms in source text.</summary>
internal sealed class PronunciationDictionary
{
    private const int MaxBytes = 256 * 1024;
    private const int MaxEntries = 2048;
    private const int MaxTokens = 12;
    private const string Word = @"[\p{L}\p{M}\p{Nd}]+(?:['’-][\p{L}\p{M}\p{Nd}]+)*";
    private static readonly Regex Token = new(Word + @"|\.", RegexOptions.NonBacktracking);
    private static readonly Regex Key = new(@"\A(?:" + Word + @"\.?)(?:\s*" + Word + @"\.?)*\z",
        RegexOptions.NonBacktracking);
    private const string BuiltIn = """
        [
          {"text":"Siobhan","ipa":"ʃəvˈɔn"},
          {"text":"Siobhán","ipa":"ʃəvˈɔn"},
          {"text":"Saoirse","ipa":"sˈɪɹʃə","en-gb":"sˈɪəʃə"}
        ]
        """;

    private readonly Node application;
    private readonly Node corrections;

    private PronunciationDictionary(Node application, Node corrections)
    {
        this.application = application;
        this.corrections = corrections;
    }

    public static PronunciationDictionary Load(string? path, IReadOnlyDictionary<char, long> vocabulary)
    {
        Node defaults = Parse(Encoding.UTF8.GetBytes(BuiltIn), vocabulary);
        if (path is null)
            return new(new Node(), defaults);

        using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
        var buffer = new byte[MaxBytes + 1];
        int length = file.ReadAtLeast(buffer, buffer.Length, false);
        if (length > MaxBytes)
            throw new InvalidDataException("The pronunciation dictionary exceeds 256 KiB.");
        return new(Parse(buffer.AsMemory(0, length), vocabulary), defaults);
    }

    internal static PronunciationDictionary ParseApplication(ReadOnlyMemory<byte> data,
        IReadOnlyDictionary<char, long> vocabulary) =>
        new(Parse(data, vocabulary), Parse(Encoding.UTF8.GetBytes(BuiltIn), vocabulary));

    private static Node Parse(ReadOnlyMemory<byte> data, IReadOnlyDictionary<char, long> vocabulary)
    {
        if (data.Span.StartsWith(new byte[] { 0xef, 0xbb, 0xbf }))
            data = data[3..];
        // Validate even text in a property that JSON's lazy decoder never reads.
        _ = new UTF8Encoding(false, true).GetCharCount(data.Span);
        using var document = JsonDocument.Parse(data, new JsonDocumentOptions { MaxDepth = 4 });
        JsonElement list = document.RootElement;
        if (list.ValueKind != JsonValueKind.Array || list.GetArrayLength() > MaxEntries)
            throw new InvalidDataException("The pronunciation dictionary must be an array of up to 2048 entries.");
        var root = new Node();
        int index = 0;
        foreach (var item in list.EnumerateArray())
        {
            index++;
            InvalidDataException Invalid(string reason) => new($"Pronunciation entry {index}: {reason}");
            if (item.ValueKind != JsonValueKind.Object)
                throw Invalid("expected an object.");
            var fields = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (var field in item.EnumerateObject())
            {
                if (field.Name is not ("text" or "ipa" or "en-us" or "en-gb") ||
                    field.Value.ValueKind != JsonValueKind.String ||
                    !fields.TryAdd(field.Name, field.Value.GetString()!.Trim()))
                    throw Invalid("unknown, duplicate, or non-string field.");
            }
            if (!fields.Remove("text", out string? key) || key.Length is 0 or > 120 || !Key.IsMatch(key))
                throw Invalid("text must contain up to 120 characters of words or abbreviations.");
            if (fields.Count == 0 || fields.Values.Any(phones => phones.Length is 0 or > 128 ||
                !ValidPhones(phones, vocabulary)))
                throw Invalid("supply 1 to 128 supported Kokoro phonemes per pronunciation.");

            var tokens = Token.Matches(key);
            if (tokens.Count > MaxTokens)
                throw Invalid("text exceeds 12 tokens including periods.");
            Node node = root;
            foreach (Match token in tokens)
            {
                string value = Canonical(token.Value);
                if (!node.Children.TryGetValue(value, out Node? child))
                    node.Children.Add(value, child = new Node());
                node = child;
            }
            if (node.Phones is not null)
                throw Invalid("duplicate term after case, Unicode, and whitespace normalization.");
            node.Phones = new Pronunciations(fields.GetValueOrDefault("ipa"),
                fields.GetValueOrDefault("en-us"), fields.GetValueOrDefault("en-gb"));
        }
        return root;
    }

    public IEnumerable<Replacement> MatchTerms(string text, char accent)
    {
        MatchCollection tokens = Token.Matches(text);
        for (int i = 0; i < tokens.Count; i++)
        {
            var match = Longest(application, i) ?? Longest(corrections, i);
            if (match is not { } found)
                continue;
            yield return found.Replacement;
            i = found.Last;
        }

        (Replacement Replacement, int Last)? Longest(Node root, int start)
        {
            (Replacement, int)? best = null;
            Node? node = root;
            int begin = tokens[start].Index;
            int end = begin;
            for (int i = start; i < tokens.Count; i++)
            {
                Match token = tokens[i];
                if (!IsWhitespace(text.AsSpan(end, token.Index - end)) ||
                    !node.Children.TryGetValue(Canonical(token.Value), out node))
                    break;
                end = token.Index + token.Length;
                if (node.Phones?.For(accent) is string phones)
                    best = (new Replacement(begin, end - begin, phones), i);
            }
            return best;
        }
    }

    public static bool ValidPhones(string phones, IReadOnlyDictionary<char, long> vocabulary) =>
        phones.Any(char.IsLetter) && phones.All(vocabulary.ContainsKey);

    private static string Canonical(string token) => token.Replace('’', '\'').Normalize();

    private static bool IsWhitespace(ReadOnlySpan<char> gap)
    {
        foreach (char character in gap)
            if (!char.IsWhiteSpace(character))
                return false;
        return true;
    }

    internal readonly record struct Replacement(int Index, int Length, string Phones);
    private sealed record Pronunciations(string? Shared, string? American, string? British)
    {
        public string? For(char accent) => (accent == 'b' ? British : American) ?? Shared;
    }

    private sealed class Node
    {
        public Dictionary<string, Node> Children { get; } = new(StringComparer.OrdinalIgnoreCase);
        public Pronunciations? Phones { get; set; }
    }
}
