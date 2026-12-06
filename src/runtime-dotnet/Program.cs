// Copyright 2027 PowerCommands
// SPDX-License-Identifier: Apache-2.0
using System.Diagnostics;
using System.Text;
using System.Text.Json;

namespace CommentaryLab.Runtime;

internal static class Program
{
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
        using Stream output = Console.OpenStandardOutput();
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
            new Worker(assets.Voices, new SpeechRenderer(engine, frontend).Render, wire).Serve(input);
            return 0;
        }
        finally
        {
            frontend?.Dispose();
            engine?.Dispose();
        }
    }
}
