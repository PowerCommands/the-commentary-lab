// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Runtime.InteropServices;
using System.Text.Json;
using Microsoft.ML.OnnxRuntime;

namespace CommentaryLab.Runtime;

internal sealed class Kokoro : IDisposable
{
    public const int SampleRate = 24_000;
    public const int MaxChunk = 400;
    public const int VoiceBytes = 510 * StyleWidth * sizeof(float);
    private const int StyleWidth = 256;
    private const int LargeChunk = 250;
    private static readonly string[] InputNames = ["input_ids", "style", "speed"];
    private static readonly string[] OutputNames = ["waveform"];

    private readonly Assets assets;
    private readonly InferenceSession session;
    private readonly CpuArenaMode arenaMode;
    private readonly Dictionary<string, float[]> voices = new(StringComparer.Ordinal);

    public IReadOnlyDictionary<char, long> Vocabulary { get; }

    public Kokoro(Assets assets, LaunchOptions options)
    {
        this.assets = assets;
        arenaMode = options.CpuArena;
        using var tokenizer = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(assets.Root, Assets.Tokenizer)));
        Vocabulary = tokenizer.RootElement.GetProperty("model").GetProperty("vocab").EnumerateObject()
            .ToDictionary(token => token.Name.Single(), token => token.Value.GetInt64());
        OrtEnv.Instance().DisableTelemetryEvents();
        using var sessionOptions = options.CreateSessionOptions();
        session = new InferenceSession(Path.Combine(assets.Root, Assets.Model), sessionOptions);
    }

    public float[] Infer(string chunk, string voice, float speed)
    {
        if (!voices.TryGetValue(voice, out float[]? pack))
        {
            using var data = File.OpenRead(Path.Combine(assets.Root, "voices", voice + ".bin"));
            if (data.Length != VoiceBytes)
                throw new InvalidDataException("A verified voice pack changed size.");
            pack = new float[VoiceBytes / sizeof(float)];
            data.ReadExactly(MemoryMarshal.AsBytes(pack.AsSpan()));
            voices.Add(voice, pack);
        }

        var ids = new long[chunk.Length + 2];
        for (int index = 0; index < chunk.Length; index++)
            ids[index + 1] = Vocabulary[chunk[index]];

        using var idInput = OrtValue.CreateTensorValueFromMemory(ids, [1, ids.Length]);
        using var styleInput = OrtValue.CreateTensorValueFromMemory(
            OrtMemoryInfo.DefaultInstance, pack.AsMemory((chunk.Length - 1) * StyleWidth, StyleWidth),
            [1, StyleWidth]);
        using var speedInput = OrtValue.CreateTensorValueFromMemory(new[] { speed }, [1]);
        using var runOptions = new RunOptions();
        if (arenaMode == CpuArenaMode.Reclaim && chunk.Length >= LargeChunk)
            runOptions.AddRunConfigEntry("memory.enable_memory_arena_shrinkage", "cpu:0");
        using var results = session.Run(runOptions, InputNames, [idInput, styleInput, speedInput], OutputNames);
        return results[0].GetTensorDataAsSpan<float>().ToArray();
    }

    public void Dispose() => session.Dispose();
}
