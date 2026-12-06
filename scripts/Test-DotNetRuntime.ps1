# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
<#
.SYNOPSIS
Exercises the extracted .NET worker on a standard Windows x64 install.
.DESCRIPTION
Run with Windows PowerShell 5.1 or later. This check can run inside an offline
clean VM with only the extraction and this script mapped into the machine.
.PARAMETER Bundle
Path to the directory containing CommentaryWorker.exe.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string] $Bundle
)

$ErrorActionPreference = 'Stop'
$runtimePath = (Resolve-Path -LiteralPath $Bundle).ProviderPath
$executable = Join-Path $runtimePath 'CommentaryWorker.exe'
if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) {
    throw 'The extracted directory must contain CommentaryWorker.exe.'
}

$launch = New-Object System.Diagnostics.ProcessStartInfo
$launch.FileName = $executable
$launch.WorkingDirectory = [System.IO.Path]::GetTempPath()
$launch.Arguments = '--cpu-profile balanced'
$launch.UseShellExecute = $false
$launch.CreateNoWindow = $true
$launch.RedirectStandardInput = $true
$launch.RedirectStandardOutput = $true
$launch.RedirectStandardError = $true
$launch.StandardOutputEncoding = [System.Text.Encoding]::UTF8
$launch.EnvironmentVariables.Clear()
$launch.EnvironmentVariables['SystemRoot'] = $env:SystemRoot
$launch.EnvironmentVariables['WINDIR'] = $env:SystemRoot
$launch.EnvironmentVariables['PATH'] = Join-Path $env:SystemRoot 'System32'
$launch.EnvironmentVariables['TEMP'] = $launch.WorkingDirectory
$launch.EnvironmentVariables['TMP'] = $launch.WorkingDirectory
$launch.EnvironmentVariables['DOTNET_ROOT'] = $launch.WorkingDirectory
$launch.EnvironmentVariables['DOTNET_ROOT_X64'] = $launch.WorkingDirectory

function Receive-Reply($Worker, $EventName, $RequestId) {
    $read = $Worker.StandardOutput.ReadLineAsync()
    if (-not $read.Wait(120000) -or $null -eq $read.Result) {
        throw "The worker exited or timed out waiting for $EventName."
    }
    $reply = ConvertFrom-Json -InputObject $read.Result
    if ($reply.event -eq 'error') {
        throw "Worker error $($reply.code). $($reply.message)"
    }
    if ($reply.event -ne $EventName -or $reply.id -ne $RequestId) {
        throw "Unexpected worker reply $($reply.event) for $($reply.id)."
    }
    return $reply
}

$worker = [System.Diagnostics.Process]::Start($launch)
$diagnostics = $worker.StandardError.ReadToEndAsync()
try {
    $null = Receive-Reply $worker 'starting' $null
    $ready = Receive-Reply $worker 'ready' $null
    if ($ready.protocol -ne 1 -or $ready.sample_rate -ne 24000) {
        throw 'Expected protocol v1 and 24 kHz output.'
    }
    $worker.StandardInput.WriteLine('{"id":"voices","op":"voices"}')
    $catalogue = Receive-Reply $worker 'voices' 'voices'
    if ($catalogue.voices.Count -ne 28) {
        throw 'Expected all 28 bundled English voices.'
    }
    foreach ($voice in 'am_michael', 'bm_george', 'bf_emma', 'af_heart') {
        if ($voice -notin $catalogue.voices) {
            throw "Missing voice $voice."
        }
        $worker.StandardInput.WriteLine(
            ('{{"id":"{0}","op":"synthesize","voice":"{0}","text":"Welcome, [Siobhan](/\u0283\u0259v\u02c8\u0254n/).","include_phonemes":true}}' -f $voice))
        $null = Receive-Reply $worker 'accepted' $voice
        $reply = Receive-Reply $worker 'completed' $voice
        $wav = [Convert]::FromBase64String($reply.wav_base64)
        if ($wav.Length -le 44 -or [Text.Encoding]::ASCII.GetString($wav, 0, 4) -ne 'RIFF' -or
            [Text.Encoding]::ASCII.GetString($wav, 8, 4) -ne 'WAVE' -or
            [BitConverter]::ToInt16($wav, 20) -ne 1 -or [BitConverter]::ToInt16($wav, 22) -ne 1 -or
            [BitConverter]::ToInt32($wav, 24) -ne 24000 -or [BitConverter]::ToInt16($wav, 34) -ne 16 -or
            [BitConverter]::ToInt32($wav, 40) -ne ($wav.Length - 44)) {
            throw "Invalid PCM16 WAV for $voice."
        }
        Write-Output "Validated $voice with $($wav.Length) WAV bytes."
    }
    $worker.StandardInput.WriteLine('{"id":"stop","op":"shutdown"}')
    $null = Receive-Reply $worker 'shutting_down' 'stop'
    $null = Receive-Reply $worker 'stopped' 'stop'
    if (-not $worker.WaitForExit(20000) -or $worker.ExitCode -ne 0) {
        throw 'The worker did not exit successfully.'
    }
}
finally {
    if (-not $worker.HasExited) {
        $worker.Kill()
        $worker.WaitForExit()
    }
    $stderr = $diagnostics.GetAwaiter().GetResult()
    if ($stderr) { [Console]::Error.Write($stderr) }
    $worker.Dispose()
}
