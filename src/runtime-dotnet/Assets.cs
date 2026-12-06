// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Security.Cryptography;
using System.Text.RegularExpressions;

namespace CommentaryLab.Runtime;

internal sealed record Assets(string Root, string[] Voices)
{
    public const string Model = "onnx/model.onnx";
    public const string Tokenizer = "tokenizer.json";
    private static readonly Regex VoicePath = new(@"\Avoices/([ab][fm]_[a-z]+)\.bin\z");

    public static Assets Verify(string root, string manifest)
    {
        var verified = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var voices = new List<string>();
        foreach (string row in File.ReadLines(manifest))
        {
            string[] columns = row.Split((char[]?)null, 2, StringSplitOptions.RemoveEmptyEntries);
            if (columns.Length != 2 || columns[0].Length != 64 || !columns[0].All(Uri.IsHexDigit))
                throw new InvalidDataException("Invalid checksum row in the asset manifest.");
            string relative = columns[1].Trim();
            if (!verified.Add(relative))
                throw new InvalidDataException("Duplicate path in the asset manifest.");

            string path = root;
            foreach (string part in relative.Split('/'))
            {
                if (part is "" or "." or ".." || part.EndsWith('.') || part.EndsWith(' ') ||
                    part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
                    throw new InvalidDataException("Invalid asset path in the SHA-256 manifest.");
                path = Path.Combine(path, part);
                if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                    throw new InvalidDataException("Asset entries must be local files and directories.");
            }

            using var stream = File.OpenRead(path);
            if (!Convert.ToHexString(SHA256.HashData(stream)).Equals(columns[0], StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException($"SHA-256 mismatch for {relative}.");
            Match match = VoicePath.Match(relative);
            if (match.Success)
            {
                if (stream.Length != Kokoro.VoiceBytes)
                    throw new InvalidDataException($"Invalid voice pack size for {relative}.");
                voices.Add(match.Groups[1].Value);
            }
        }
        if (!verified.Contains(Model) || !verified.Contains(Tokenizer) || voices.Count == 0)
            throw new InvalidDataException("The manifest must cover FP32, the tokenizer and an English voice.");
        return new Assets(root, voices.Order(StringComparer.Ordinal).ToArray());
    }
}
