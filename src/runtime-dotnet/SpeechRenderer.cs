// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Diagnostics;

namespace CommentaryLab.Runtime;

internal sealed class SpeechRenderer(Kokoro engine, EnglishFrontend frontend)
{
    public Dictionary<string, object?> Render(SpeechRequest request, CancellationToken cancellation)
    {
        var timer = Stopwatch.StartNew();
        int count = request.Segments.Length;
        var segments = new float[count][];
        var segmentFrames = new int[count];
        var pauses = new int[count - 1];
        var phonemes = new IReadOnlyList<string>[count];
        int inferenceChunks = 0;
        double? first = null;
        for (int index = 0; index < count; index++)
        {
            cancellation.ThrowIfCancellationRequested();
            var segment = request.Segments[index];
            var chunks = segment.Chunks is null
                ? frontend.Phonemize(segment.Text!, request.Voice[0])
                : frontend.ValidateChunks(segment.Chunks);
            phonemes[index] = chunks;
            var waves = new List<float[]>(chunks.Count);
            foreach (string chunk in chunks)
            {
                cancellation.ThrowIfCancellationRequested();
                float[] wave = engine.Infer(chunk, request.Voice, segment.Speed);
                first ??= timer.Elapsed.TotalSeconds;
                cancellation.ThrowIfCancellationRequested();
                if (wave.Length == 0 || !wave.All(float.IsFinite))
                    throw new InvalidDataException("Expected finite, non-empty mono audio from inference.");
                waves.Add(wave);
                inferenceChunks++;
            }

            float[] samples = waves.Count == 1 ? waves[0] : waves.SelectMany(wave => wave).ToArray();
            ApplyFades(samples, Frames(request.FadeMs), index > 0, index < count - 1);
            segments[index] = samples;
            segmentFrames[index] = samples.Length;
            if (index < pauses.Length)
                pauses[index] = Frames(segment.PauseMs);
        }

        double rendered = timer.Elapsed.TotalSeconds;
        int frameCount = segmentFrames.Sum() + pauses.Sum();
        byte[] wav = EncodeWav(segments, pauses, frameCount, cancellation);
        var fields = new Dictionary<string, object?>
        {
            ["voice"] = request.Voice,
            ["sample_rate"] = Kokoro.SampleRate,
            ["channels"] = 1,
            ["sample_width"] = 2,
            ["audio_seconds"] = (double)frameCount / Kokoro.SampleRate,
            ["segment_frames"] = segmentFrames,
            ["pause_frames"] = pauses,
            ["first_waveform_seconds"] = first,
            ["render_seconds"] = rendered,
            ["wav_ready_seconds"] = timer.Elapsed.TotalSeconds,
            ["inference_chunks"] = inferenceChunks,
            ["wav_base64"] = wav,
        };
        if (request.IncludePhonemes)
            fields["phonemes"] = phonemes;
        return fields;
    }

    private static int Frames(int milliseconds) => milliseconds * Kokoro.SampleRate / 1000;

    internal static void ApplyFades(float[] speech, int frames, bool fadeIn, bool fadeOut)
    {
        int edge = Math.Min(frames, speech.Length / 2);
        for (int index = 0; index < edge; index++)
        {
            float ramp = edge == 1 ? 0 : (float)((double)index / (edge - 1));
            if (fadeIn)
                speech[index] *= ramp;
            if (fadeOut)
                speech[^(index + 1)] *= ramp;
        }
    }

    internal static byte[] EncodeWav(float[][] segments, int[] pauses, int frames, CancellationToken cancellation)
    {
        int dataBytes = checked(frames * sizeof(short));
        var wav = new byte[checked(44 + dataBytes)];
        using var target = new MemoryStream(wav);
        using var writer = new BinaryWriter(target);
        writer.Write("RIFF"u8);
        writer.Write(dataBytes + 36);
        writer.Write("WAVEfmt "u8);
        writer.Write(16);
        writer.Write((short)1);
        writer.Write((short)1);
        writer.Write(Kokoro.SampleRate);
        writer.Write(Kokoro.SampleRate * 2);
        writer.Write((short)2);
        writer.Write((short)16);
        writer.Write("data"u8);
        writer.Write(dataBytes);
        for (int index = 0; index < segments.Length; index++)
        {
            cancellation.ThrowIfCancellationRequested();
            foreach (float sample in segments[index])
                writer.Write((short)Math.Clamp(MathF.Round(sample * 32768), -32768, 32767));
            if (index < pauses.Length)
                target.Position += pauses[index] * sizeof(short);
        }
        return wav;
    }
}
