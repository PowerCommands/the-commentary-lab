// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Win32.SafeHandles;

namespace CommentaryLab.Runtime;

internal sealed class EnglishFrontend : IDisposable
{
    private static readonly Regex Override = new(@"\[[^\[\]\r\n]+\]\(/([^/\r\n]+?)/\)",
        RegexOptions.NonBacktracking);
    private static readonly Regex SentenceEnd = new("[.!?…][\"”)]*(?=\\s)");
    private static readonly Regex SaintInStreetName = new(
        @"\bSt\.(?=[ \t]+\p{Lu}[\p{L}\p{M}'’-]*(?:[ \t]+\p{Lu}[\p{L}\p{M}'’-]*){0,2}[ \t]+(?:Street|Road|Avenue|Square|Place|Lane)\b)");
    private readonly IReadOnlyDictionary<char, long> vocabulary;
    private readonly PronunciationDictionary dictionary;
    private readonly PhonemizerHandle handle;

    public EnglishFrontend(IReadOnlyDictionary<char, long> vocabulary, PronunciationDictionary dictionary)
    {
        this.vocabulary = vocabulary;
        this.dictionary = dictionary;
        if (Marshal.PtrToStringUTF8(Native.uccharan_version()) != "1.2.1")
            throw new InvalidOperationException("The worker requires uccharan 1.2.1.");
        handle = Native.uccharan_new();
        if (handle.IsInvalid)
        {
            handle.Dispose();
            throw new InvalidOperationException("Could not initialize the English frontend.");
        }
    }

    public List<string> Phonemize(string text, char accent)
    {
        string language = accent == 'b' ? "en-gb" : "en-us";
        return Split(ApplyPronunciations(text, accent, vocabulary, dictionary,
            part => Pronounce(part, language)));
    }

    internal static string ApplyPronunciations(string text, char accent, IReadOnlyDictionary<char, long> vocabulary,
        PronunciationDictionary dictionary, Func<string, string> pronounce)
    {
        var result = new StringBuilder();
        bool usedDictionary = false;
        int offset = 0;
        foreach (Match match in Override.Matches(text))
        {
            AppendTerms(text[offset..match.Index]);
            string phones = match.Groups[1].Value.Trim();
            if (!PronunciationDictionary.ValidPhones(phones, vocabulary))
                throw new SpeechTextException("The pronunciation override contains unsupported phonemes.");
            result.Append(phones);
            offset = match.Index + match.Length;
        }
        AppendTerms(text[offset..]);
        if (usedDictionary && result.Length > 16_000)
            throw new SpeechTextException("Dictionary expansion exceeds 16000 phonemes in one segment.");
        return new string(result.ToString().Where(vocabulary.ContainsKey).ToArray());

        void AppendTerms(string part)
        {
            int start = 0;
            foreach (var term in dictionary.MatchTerms(part, accent))
            {
                AppendText(part[start..term.Index]);
                result.Append(term.Phones);
                start = term.Index + term.Length;
                usedDictionary = true;
            }
            AppendText(part[start..]);
        }

        void AppendText(string part)
        {
            if (part.Length == 0)
                return;
            bool leading = char.IsWhiteSpace(part[0]);
            bool trailing = char.IsWhiteSpace(part[^1]);
            if (leading && result.Length > 0)
                result.Append(' ');
            string trimmed = part.Trim();
            if (trimmed.Length == 0)
                return;
            result.Append(pronounce(NormalizeStreetName(trimmed)));
            if (trailing)
                result.Append(' ');
        }
    }

    internal static string NormalizeStreetName(string text) => SaintInStreetName.Replace(text, "Saint");

    public IReadOnlyList<string> ValidateChunks(IReadOnlyList<string> chunks)
    {
        foreach (string chunk in chunks)
            if (chunk.Length is 0 or > Kokoro.MaxChunk ||
                !chunk.Any(char.IsLetter) || !chunk.All(vocabulary.ContainsKey))
                throw new SpeechTextException("Each phoneme chunk needs 1 to 400 supported phonemes with a letter.");
        return chunks;
    }

    internal static List<string> Split(string phonemes)
    {
        if (!phonemes.Any(char.IsLetter))
            throw new SpeechTextException("The input contains no pronounceable English text.");

        var chunks = new List<string>();
        string remaining = phonemes.Trim();
        while (remaining.Length > Kokoro.MaxChunk)
        {
            string window = remaining[..(Kokoro.MaxChunk + 1)];
            Match? sentence = SentenceEnd.Matches(window).LastOrDefault();
            int end = sentence is not null && sentence.Index + sentence.Length >= Kokoro.MaxChunk / 2
                ? sentence.Index + sentence.Length
                : window.LastIndexOf(' ');
            if (end <= 0)
                throw new SpeechTextException("A single phoneme sequence exceeds 400 tokens.");
            chunks.Add(remaining[..end].TrimEnd());
            remaining = remaining[end..].TrimStart();
        }
        if (remaining.Length > 0)
            chunks.Add(remaining);
        return chunks;
    }

    private string Pronounce(string text, string language)
    {
        IntPtr result = Native.uccharan_phonemize(handle, text, language, "kokoro", 0);
        try
        {
            return Marshal.PtrToStringUTF8(result)
                ?? throw new SpeechTextException("The English frontend rejected the input.");
        }
        finally
        {
            Native.uccharan_string_free(result);
        }
    }

    public void Dispose() => handle.Dispose();

    private sealed class PhonemizerHandle : SafeHandleZeroOrMinusOneIsInvalid
    {
        private PhonemizerHandle() : base(true) { }

        protected override bool ReleaseHandle()
        {
            Native.uccharan_free(handle);
            return true;
        }
    }

    private static class Native
    {
        private const DllImportSearchPath Local = DllImportSearchPath.AssemblyDirectory |
            DllImportSearchPath.UseDllDirectoryForDependencies;

        [DllImport("uccharan", CallingConvention = CallingConvention.Cdecl)]
        [DefaultDllImportSearchPaths(Local)]
        public static extern IntPtr uccharan_version();

        [DllImport("uccharan", CallingConvention = CallingConvention.Cdecl)]
        [DefaultDllImportSearchPaths(Local)]
        public static extern PhonemizerHandle uccharan_new();

        [DllImport("uccharan", CallingConvention = CallingConvention.Cdecl)]
        [DefaultDllImportSearchPaths(Local)]
        public static extern void uccharan_free(IntPtr phonemizer);

        [DllImport("uccharan", CallingConvention = CallingConvention.Cdecl)]
        [DefaultDllImportSearchPaths(Local)]
        public static extern IntPtr uccharan_phonemize(PhonemizerHandle phonemizer,
            [MarshalAs(UnmanagedType.LPUTF8Str)] string text,
            [MarshalAs(UnmanagedType.LPUTF8Str)] string language,
            [MarshalAs(UnmanagedType.LPUTF8Str)] string profile, uint flags);

        [DllImport("uccharan", CallingConvention = CallingConvention.Cdecl)]
        [DefaultDllImportSearchPaths(Local)]
        public static extern void uccharan_string_free(IntPtr text);
    }
}

internal sealed class SpeechTextException(string message) : Exception(message);
