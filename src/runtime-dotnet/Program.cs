// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Diagnostics;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using Microsoft.Win32.SafeHandles;

namespace CommentaryLab.Runtime;

internal static class Program
{
    private const uint ApplicationDirectory = 0x0200;
    private const uint SystemDirectory = 0x0800;
    private const int StandardOutputHandle = -11;
    private const uint PipeFileType = 3;

    [DllImport("kernel32.dll", SetLastError = true)]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetDefaultDllDirectories(uint flags);

    [DllImport("kernel32.dll")]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static extern IntPtr GetStdHandle(int standardHandle);

    [DllImport("kernel32.dll")]
    [DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
    private static extern uint GetFileType(IntPtr handle);

    private static Stream OpenProtocolOutput()
    {
        var handle = GetStdHandle(StandardOutputHandle);
        // Windows ConsoleStream treats a broken output pipe as a successful write.
        // PipeStream reports the disconnect so the worker can retire pending work.
        return GetFileType(handle) == PipeFileType
            ? new AnonymousPipeClientStream(PipeDirection.Out, new SafePipeHandle(handle, ownsHandle: false))
            : Console.OpenStandardOutput();
    }

    public static int Main(string[] args)
    {
        LaunchOptions options;
        try
        {
            if (args is ["--help"])
            {
                Console.Error.WriteLine(LaunchOptions.Usage);
                return 0;
            }
            options = LaunchOptions.Parse(args);
        }
        catch (ArgumentException error)
        {
            Console.Error.WriteLine(error.Message);
            Console.Error.WriteLine(LaunchOptions.Usage);
            return 2;
        }

        // The native frontend may load optional packs in other modes. Restrict its
        // process configuration to built-in English and disable its downloader.
        Environment.SetEnvironmentVariable("UCCHARAN_OFFLINE", "1");
        Environment.SetEnvironmentVariable("UCCHARAN_DATA_DIR", null);

        using Stream input = Console.OpenStandardInput();
        using Stream output = OpenProtocolOutput();
        var wire = new Protocol(output);
        try
        {
            return Run(options, wire, input);
        }
        catch (IOException)
        {
            return 1;
        }
    }

    private static int Run(LaunchOptions options, Protocol wire, Stream input)
    {
        var timer = Stopwatch.StartNew();
        wire.Send("starting", null, Protocol.VersionFields());
        Assets assets;
        try
        {
            assets = Assets.Verify(options.ModelDirectory, options.Manifest);
        }
        catch (Exception error) when (error is IOException or InvalidDataException or ArgumentException or UnauthorizedAccessException)
        {
            Console.Error.WriteLine($"Asset verification failed. {error.Message}");
            wire.Error(null, "asset_verification_failed",
                "A required model asset or checksum manifest failed verification.");
            return 1;
        }

        double verified = timer.Elapsed.TotalSeconds;
        double loaded = verified;
        Kokoro? engine = null;
        EnglishFrontend? frontend = null;
        try
        {
            try
            {
                if (!SetDefaultDllDirectories(ApplicationDirectory | SystemDirectory))
                    throw new System.ComponentModel.Win32Exception(Marshal.GetLastPInvokeError(),
                        "Could not restrict the worker DLL search path.");
                engine = new Kokoro(assets, options);
                loaded = timer.Elapsed.TotalSeconds;
                PronunciationDictionary dictionary;
                try
                {
                    dictionary = PronunciationDictionary.Load(options.PronunciationDictionary, engine.Vocabulary);
                }
                catch (Exception error) when (options.PronunciationDictionary is not null &&
                    error is IOException or InvalidDataException or UnauthorizedAccessException or
                        JsonException or DecoderFallbackException or InvalidOperationException)
                {
                    Console.Error.WriteLine($"Invalid --pronunciation-dictionary file. {error.Message}");
                    wire.Error(null, "invalid_configuration",
                        "The configured pronunciation dictionary is missing, unreadable, or invalid.");
                    return 1;
                }
                frontend = new EnglishFrontend(engine.Vocabulary, dictionary);
                foreach (char accent in assets.Voices.Select(voice => voice[0]).Distinct())
                    frontend.Phonemize("Ready.", accent);
            }
            catch (Exception error)
            {
                Console.Error.WriteLine($"Runtime initialization failed ({error.GetType().Name}). {error.Message}");
                wire.Error(null, "initialization_failed",
                    "Check the installed engine, English resources and native libraries.");
                return 1;
            }

            var ready = Protocol.VersionFields();
            ready["sample_rate"] = Kokoro.SampleRate;
            ready["queue_capacity"] = Worker.QueueCapacity;
            ready["asset_verification_seconds"] = verified;
            ready["model_load_seconds"] = loaded - verified;
            ready["language_init_seconds"] = timer.Elapsed.TotalSeconds - loaded;
            wire.Send("ready", null, ready);
            new Worker(assets.Voices, new SpeechRenderer(engine, frontend).Render, wire,
                options.MemoryDiagnostics).Serve(input);
            return 0;
        }
        finally
        {
            frontend?.Dispose();
            engine?.Dispose();
        }
    }
}
