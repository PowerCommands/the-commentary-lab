// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using CommentaryLab.Runtime;

Check("Frame and recover after an oversized line", () =>
{
    using var input = new MemoryStream(Encoding.UTF8.GetBytes(new string(' ', Protocol.MaxLine) + "\n{}\r\n"));
    var buffer = new byte[Protocol.MaxLine];
    Assert(Protocol.ReadLine(input, buffer) == Protocol.MaxLine + 1);
    int count = Protocol.ReadLine(input, buffer);
    using var document = Protocol.Parse(buffer.AsMemory(0, count));
    Assert(count == 4 && document.RootElement.ValueKind == JsonValueKind.Object);
    Assert(Protocol.ReadLine(input, buffer) == 0);
    Throws<DecoderFallbackException>(() => Protocol.Parse(new byte[] { 0xff }));
    Throws<JsonException>(() => Protocol.Parse("[]"u8.ToArray()));
});
Check("Publish a complete Base64 WAV across streamed JSON segments", () =>
{
    using var output = new MemoryStream();
    var protocol = new Protocol(output);
    byte[] wav = Enumerable.Range(0, 60_001).Select(index => (byte)(index % 256)).ToArray();
    protocol.Send("completed", "wav", new() { ["wav_base64"] = wav, ["after_audio"] = true });
    protocol.Send("stopped", "stop");
    string[] lines = Encoding.UTF8.GetString(output.ToArray()).Split('\n', StringSplitOptions.RemoveEmptyEntries);
    using var result = JsonDocument.Parse(lines[0]);
    Assert(result.RootElement.GetProperty("wav_base64").GetBytesFromBase64().SequenceEqual(wav));
    Assert(result.RootElement.GetProperty("after_audio").GetBoolean());
    Assert(lines[1] == """{"event":"stopped","id":"stop"}""");
});
Check("Verify local asset identity and reject malformed manifest paths", () =>
{
    DirectoryInfo root = Directory.CreateTempSubdirectory("commentary-assets-");
    try
    {
        var assets = new Dictionary<string, byte[]>
        {
            [Assets.Model] = [1], [Assets.Tokenizer] = [2], ["voices/af_heart.bin"] = new byte[Kokoro.VoiceBytes],
        };
        foreach (var (relative, data) in assets)
        {
            string path = Path.Combine(root.FullName, relative);
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            File.WriteAllBytes(path, data);
        }
        string manifest = Path.Combine(root.FullName, "checksums.txt");
        string rows = string.Join('\n', assets.Select(asset =>
            $"{Convert.ToHexString(SHA256.HashData(asset.Value))}  {asset.Key}"));
        File.WriteAllText(manifest, rows, Encoding.UTF8);
        Assert(Assets.Verify(root.FullName, manifest).Voices.SequenceEqual(["af_heart"]));
        foreach (string invalid in new[] { "../tokenizer.json", "onnx//model.onnx", "NUL.txt", "tokenizer.json. ",
                                           "VOICE/../tokenizer.json", "tokenizer.json:data" })
        {
            File.WriteAllText(manifest, new string('0', 64) + "  " + invalid);
            Throws<InvalidDataException>(() => Assets.Verify(root.FullName, manifest));
        }
        File.WriteAllBytes(manifest, new byte[256 * 1024 + 1]);
        Throws<InvalidDataException>(() => Assets.Verify(root.FullName, manifest));
    }
    finally
    {
        root.Delete(recursive: true);
    }
});
Check("Apply expression defaults and segment overrides", () =>
{
    var request = Parse("""
        {"voice":"am_michael","profile":"dramatic","include_phonemes":true,
         "segments":[{"text":"First.","pause_after_ms":550},{"text":"Second.","speed":1.2}]}
        """);
    Assert(request.FadeMs == 5 && request.IncludePhonemes && request.Segments.Length == 2);
    Assert(request.Segments[0].Speed == .94f && request.Segments[0].PauseMs == 550);
    Assert(request.Segments[1].Speed == 1.2f);
    Assert(Parse("""{"voice":"am_michael","phoneme_chunks":["həlˈO."]}""").Segments[0].Chunks![0] == "həlˈO.");
});
Check("Reject out-of-range and ambiguous input", () =>
{
    Throws<ArgumentException>(() => Parse("""{"voice":"am_michael","text":"ok","speed":0.499999999}"""));
    Throws<ArgumentException>(() => Parse("""{"voice":"am_michael","text":"a","phoneme_chunks":["b"]}"""));
    Throws<ArgumentException>(() => Parse("""{"voice":"am_michael","segments":[{"text":"a","pause_after_ms":1}]}"""));
    Throws<ArgumentException>(() => Parse("""{"voice":"am_michael","text":"\u0000"}"""));
    Throws<ArgumentException>(() => Parse("""{"voice":"am_michael","text":"\uD800"}"""));
    string astral = string.Concat(Enumerable.Repeat("😀", 4000));
    Assert(Parse(JsonSerializer.Serialize(new { voice = "am_michael", text = astral })).Segments[0].Text == astral);
    Throws<ArgumentException>(() => Parse(JsonSerializer.Serialize(new { voice = "am_michael", text = astral + "x" })));
});
Check("Prefer sentence boundaries and enforce the Kokoro chunk limit", () =>
{
    string sentence = string.Join(' ', Enumerable.Repeat("hello", 42)) + ".";
    var chunks = EnglishFrontend.Split(sentence + " " + sentence);
    Assert(chunks.SequenceEqual([sentence, sentence]));
    Assert(EnglishFrontend.Split(new string('a', 399) + ".").Single().Length == 400);
    Throws<SpeechTextException>(() => EnglishFrontend.Split(new string('a', 401)));
    Throws<SpeechTextException>(() => EnglishFrontend.Split("!?"));
});
Check("Validate dictionary schema, normalized duplicates, and phonemes", () =>
{
    var vocab = Vocabulary();
    Throws<InvalidDataException>(() => PronunciationDictionary.ParseApplication("{}"u8.ToArray(), vocab));
    Throws<JsonException>(() => PronunciationDictionary.ParseApplication("["u8.ToArray(), vocab));
    Throws<DecoderFallbackException>(() => PronunciationDictionary.ParseApplication(new byte[] { 0xff }, vocab));
    foreach (string invalid in new[]
    {
        """[{"text":"term","ipa":"☃"}]""",
        """[{"text":"term","ipa":"."}]""",
        """[{"text":"term","ipa":"a","ipa":"b"}]""",
        """[{"text":"term"}]""",
        """[{"text":"term","en":"a"}]""",
        """[{"text":"term","ipa":3}]""",
        """[{"text":"term, two","ipa":"a"}]""",
        """[{"text":"CAFÉ  Road","ipa":"a"},{"text":"cafe\u0301 road","ipa":"b"}]""",
    })
        Throws<InvalidDataException>(() => PronunciationDictionary.ParseApplication(Encoding.UTF8.GetBytes(invalid), vocab));
    byte[] bom = [0xef, 0xbb, 0xbf, .. "[]"u8];
    Assert(!PronunciationDictionary.ParseApplication(bom, vocab).MatchTerms("Nguyen", 'a').Any());
});
Check("Apply inline, accent, application, and built-in pronunciation precedence", () =>
{
    var vocab = Vocabulary();
    var dictionary = PronunciationDictionary.ParseApplication("""
        [{"text":"St. James Street","ipa":"a"},
         {"text":"Nguyen","ipa":"wɪn","en-gb":"ŋwɪn"},
         {"text":"Nguyen Lake","en-us":"b"},
         {"text":"Siobhan","en-us":"e"},
         {"text":"Qzxwv","ipa":"kɪks"},
         {"text":"Zyvraq","ipa":"zɪvɹæk"}]
        """u8.ToArray(), vocab);
    string Apply(string text, char accent) => EnglishFrontend.ApplyPronunciations(text, accent,
        vocab, dictionary, part => part);
    Assert(Apply("[Nguyen](/b/) NGUYEN LAKE", 'a') == "b b");
    Assert(Apply("NGUYEN LAKE", 'b') == "ŋwɪn LAKE");
    Assert(Apply("Siobhan, Saoirse.", 'a') == "e, sˈɪɹʃə.");
    Assert(Apply("Siobhan", 'b') == "ʃəvˈɔn");
    Assert(Apply("St. James Street.", 'a') == "a.");
    Assert(Apply("Qzxwv Zyvraq", 'a') == "kɪks zɪvɹæk");
    Assert(!dictionary.MatchTerms("Qzxwvs", 'a').Any());
    Assert(EnglishFrontend.NormalizeStreetName("Meet on St. James Street.") == "Meet on Saint James Street.");
    Assert(EnglishFrontend.NormalizeStreetName("Walk along Main St. Turn left.") == "Walk along Main St. Turn left.");
    Assert(EnglishFrontend.NormalizeStreetName("Starts at 8:05 a.m. on 06/12/2026.") ==
        "Starts at 8:05 a.m. on 06/12/2026.");
});
Check("Encode PCM16 saturation, ties to even, and exact silence", () =>
{
    float[] speech = [1, 1, 1, 1, 1, 1];
    SpeechRenderer.ApplyFades(speech, 3, fadeIn: true, fadeOut: true);
    Assert(speech.SequenceEqual([0, .5f, 1, 1, .5f, 0]));
    byte[] wav = SpeechRenderer.EncodeWav([[-1.2f, .5f / 32768, 1.5f / 32768, 1.2f], [.5f]],
        [2], 7, CancellationToken.None);
    Assert(wav.AsSpan(0, 4).SequenceEqual("RIFF"u8));
    Assert(BinaryPrimitives.ReadInt32LittleEndian(wav.AsSpan(24)) == 24000);
    Assert(BinaryPrimitives.ReadInt32LittleEndian(wav.AsSpan(40)) == 14);
    Assert(Enumerable.Range(0, 7).Select(i => BinaryPrimitives.ReadInt16LittleEndian(wav.AsSpan(44 + 2 * i)))
        .SequenceEqual(new short[] { -32768, 0, 2, 32767, 0, 0, 16384 }));
});
Check("Drain accepted jobs in order on EOF without a model", () =>
{
    using var stream = new MemoryStream();
    var worker = new Worker(["am_michael"], (request, _) => new() { ["voice"] = request.Voice },
        new Protocol(stream));
    using var input = new MemoryStream(Encoding.UTF8.GetBytes(
        "{\"op\":\"synthesize\",\"id\":\"a\",\"voice\":\"am_michael\",\"text\":\"One.\"}\n" +
        "{\"op\":\"synthesize\",\"id\":\"b\",\"voice\":\"am_michael\",\"text\":\"Two.\"}\n"));
    worker.Serve(input);
    var completed = Encoding.UTF8.GetString(stream.ToArray()).Split('\n', StringSplitOptions.RemoveEmptyEntries)
        .Where(line => line.Contains("\"completed\"", StringComparison.Ordinal));
    Assert(completed.SequenceEqual(["{\"event\":\"completed\",\"id\":\"a\",\"voice\":\"am_michael\"}",
        "{\"event\":\"completed\",\"id\":\"b\",\"voice\":\"am_michael\"}"]));
});

static SpeechRequest Parse(string text)
{
    using var json = JsonDocument.Parse(text);
    return SpeechRequest.Parse(Protocol.Fields(json.RootElement), ["am_michael"]);
}

static Dictionary<char, long> Vocabulary() =>
    " abeksvwzAILKE,.ʃəˈɔnɪɹʊŋiæe".Distinct().ToDictionary(character => character, _ => 1L);

static void Check(string name, Action test)
{
    test();
    Console.WriteLine($"PASS {name}");
}

static void Assert(bool condition)
{
    if (!condition)
        throw new InvalidOperationException("The test condition failed.");
}

static void Throws<T>(Action action) where T : Exception
{
    try { action(); }
    catch (T) { return; }
    throw new InvalidOperationException($"Expected {typeof(T).Name}.");
}

namespace CommentaryLab.Runtime
{
    // Keep unit tests runnable without restoring ONNX Runtime or loading model and linguistic assets.
    internal sealed class Kokoro
    {
        public const int SampleRate = 24000;
        public const int MaxChunk = 400;
        public const int VoiceBytes = 510 * 256 * sizeof(float);

        public float[] Infer(string chunk, string voice, float speed) =>
            throw new InvalidOperationException("Unit tests cannot call the model.");
    }
}
