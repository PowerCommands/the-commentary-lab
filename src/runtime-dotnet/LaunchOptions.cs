// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Globalization;
using Microsoft.ML.OnnxRuntime;

namespace CommentaryLab.Runtime;

internal enum CpuArenaMode { Enabled, Disabled, Reclaim }

internal sealed record LaunchOptions(string ModelDirectory, string Manifest, string? PronunciationDictionary, int IntraThreads,
    int InterThreads, ExecutionMode Execution, GraphOptimizationLevel Graph, bool Spin, CpuArenaMode CpuArena,
    bool MemoryDiagnostics)
{
    public const string Usage = """
        Usage: CommentaryWorker [--model-dir DIR] [--manifest FILE] [--model model.onnx]
               [--pronunciation-dictionary FILE]
               [--cpu-profile default|low-impact|balanced|performance]
               [--intra-threads N] [--inter-threads N] [--execution sequential|parallel]
               [--graph disabled|basic|extended|all] [--spin|--no-spin]
               [--cpu-arena enabled|disabled|reclaim] [--memory-diagnostics]
        """;

    public static LaunchOptions Parse(string[] args)
    {
        string modelDirectory = Path.Combine(AppContext.BaseDirectory, "models");
        string manifest = Path.Combine(AppContext.BaseDirectory, "kokoro-sha256.txt");
        string? dictionary = null;
        string preset = "default";
        int? intra = null;
        int inter = 0;
        bool? spin = null;
        var arena = CpuArenaMode.Reclaim;
        bool memoryDiagnostics = false;
        var execution = ExecutionMode.ORT_SEQUENTIAL;
        var graph = GraphOptimizationLevel.ORT_ENABLE_ALL;
        for (int index = 0; index < args.Length; index++)
        {
            string key = args[index];
            switch (key)
            {
                case "--model-dir": modelDirectory = Value(); break;
                case "--manifest": manifest = Value(); break;
                case "--pronunciation-dictionary":
                    if (dictionary is not null)
                        throw new ArgumentException("Supply at most one --pronunciation-dictionary file.");
                    dictionary = Value();
                    break;
                case "--model":
                    if (Value() != "model.onnx")
                        throw new ArgumentException("The .NET worker supports only the FP32 model.onnx graph.");
                    break;
                case "--cpu-profile": preset = Value(); break;
                case "--intra-threads": intra = Threads(Value(), 1, key); break;
                case "--inter-threads": inter = Threads(Value(), 0, key); break;
                case "--spin": spin = true; break;
                case "--no-spin": spin = false; break;
                case "--cpu-arena":
                    arena = Value() switch
                    {
                        "enabled" => CpuArenaMode.Enabled,
                        "disabled" => CpuArenaMode.Disabled,
                        "reclaim" => CpuArenaMode.Reclaim,
                        _ => throw new ArgumentException("Select enabled, disabled, or reclaim for the CPU memory arena."),
                    };
                    break;
                case "--memory-diagnostics": memoryDiagnostics = true; break;
                case "--execution":
                    execution = Value() switch
                    {
                        "sequential" => ExecutionMode.ORT_SEQUENTIAL,
                        "parallel" => ExecutionMode.ORT_PARALLEL,
                        _ => throw new ArgumentException("Select sequential or parallel execution."),
                    };
                    break;
                case "--graph":
                    graph = Value() switch
                    {
                        "disabled" => GraphOptimizationLevel.ORT_DISABLE_ALL,
                        "basic" => GraphOptimizationLevel.ORT_ENABLE_BASIC,
                        "extended" => GraphOptimizationLevel.ORT_ENABLE_EXTENDED,
                        "all" => GraphOptimizationLevel.ORT_ENABLE_ALL,
                        _ => throw new ArgumentException("Select disabled, basic, extended, or all graph optimization."),
                    };
                    break;
                default: throw new ArgumentException("Unsupported launch argument. See --help.");
            }

            string Value()
            {
                if (++index >= args.Length || string.IsNullOrEmpty(args[index]) ||
                    args[index].StartsWith("--", StringComparison.Ordinal))
                    throw new ArgumentException($"Provide a value for {key}.");
                return args[index];
            }
        }

        int presetThreads = preset switch
        {
            "default" or "performance" => 4,
            "low-impact" => 1,
            "balanced" => 2,
            _ => throw new ArgumentException("Select default, low-impact, balanced, or performance."),
        };
        return new LaunchOptions(Path.GetFullPath(modelDirectory), Path.GetFullPath(manifest),
            dictionary is null ? null : Path.GetFullPath(dictionary),
            intra ?? presetThreads, inter, execution, graph, spin ?? (preset == "default"), arena, memoryDiagnostics);
    }

    private static int Threads(string value, int minimum, string key) =>
        int.TryParse(value, NumberStyles.None, CultureInfo.InvariantCulture, out int count) && count >= minimum
            ? count : throw new ArgumentException($"Provide an integer of at least {minimum} for {key}.");

    public SessionOptions CreateSessionOptions()
    {
        var options = new SessionOptions
        {
            IntraOpNumThreads = IntraThreads,
            InterOpNumThreads = InterThreads,
            ExecutionMode = Execution,
            GraphOptimizationLevel = Graph,
            EnableCpuMemArena = CpuArena != CpuArenaMode.Disabled,
            LogSeverityLevel = OrtLoggingLevel.ORT_LOGGING_LEVEL_ERROR,
        };
        foreach (string pool in new[] { "intra", "inter" })
            options.AddSessionConfigEntry($"session.{pool}_op.allow_spinning", Spin ? "1" : "0");
        return options;
    }
}
