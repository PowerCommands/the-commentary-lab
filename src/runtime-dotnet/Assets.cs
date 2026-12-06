// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace CommentaryLab.Runtime;

internal sealed record Assets(string Root, string[] Voices)
{
    public const string Model = "onnx/model.onnx";
    public const string Tokenizer = "tokenizer.json";
    private const int MaxManifestBytes = 256 * 1024;
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);
    private static readonly Regex VoicePath = new(@"\Avoices/([ab][fm]_[a-z]+)\.bin\z");
    private static readonly Regex DeviceName = new(
        @"\A(CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³])\z",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    public static Assets Verify(string root, string manifest)
    {
        RejectReparsePoint(root);
        RejectReparsePoint(manifest);
        using var stream = File.OpenRead(manifest);
        if (stream.Length > MaxManifestBytes)
            throw new InvalidDataException("The asset manifest exceeds 256 KiB.");
        var bytes = new byte[(int)stream.Length];
        stream.ReadExactly(bytes);
        if (stream.ReadByte() != -1)
            throw new InvalidDataException("The asset manifest changed size while being read.");
        using var rows = new StringReader(StrictUtf8.GetString(bytes).TrimStart('\uFEFF'));
        var verified = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var voices = new List<string>();
        while (rows.ReadLine() is { } row)
        {
            string[] columns = row.Split((char[]?)null, 2, StringSplitOptions.RemoveEmptyEntries);
            if (columns.Length != 2 || columns[0].Length != 64 || !columns[0].All(Uri.IsHexDigit))
                throw new InvalidDataException("Invalid checksum row in the asset manifest.");
            string relative = columns[1].Trim();
            if (!verified.Add(relative))
                throw new InvalidDataException("Duplicate path in the asset manifest.");

            string[] parts = relative.Split('/');
            foreach (string part in parts)
            {
                if (part is "" or "." or ".." || part.EndsWith('.') || part.EndsWith(' ') ||
                    part.Contains(':') || part.Contains('\\') || part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
                    DeviceName.IsMatch(part.Split('.', 2)[0].TrimEnd(' ')))
                    throw new InvalidDataException("Invalid asset path in the SHA-256 manifest.");
            }
            string path = root;
            foreach (string part in parts)
            {
                path = Path.Combine(path, part);
                RejectReparsePoint(path);
            }

            using var asset = File.OpenRead(path);
            if (!Convert.ToHexString(SHA256.HashData(asset)).Equals(columns[0], StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException($"SHA-256 mismatch for {relative}.");
            Match match = VoicePath.Match(relative);
            if (match.Success)
            {
                if (asset.Length != Kokoro.VoiceBytes)
                    throw new InvalidDataException($"Invalid voice pack size for {relative}.");
                voices.Add(match.Groups[1].Value);
            }
        }
        if (!verified.Contains(Model) || !verified.Contains(Tokenizer) || voices.Count == 0)
            throw new InvalidDataException("The manifest must cover FP32, the tokenizer and an English voice.");
        return new Assets(root, voices.Order(StringComparer.Ordinal).ToArray());
    }

    private static void RejectReparsePoint(string path)
    {
        if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException("The manifest, model directory and asset entries must not be reparse points.");
    }
}
