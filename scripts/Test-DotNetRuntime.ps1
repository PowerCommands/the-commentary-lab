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
.PARAMETER PronunciationDictionary
Path to the bundled example dictionary. Defaults to pronunciations.example.json in the bundle.
.PARAMETER RequireReadOnly
Require the current account to be unable to create a file in the install directory.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string] $Bundle,
    [string] $PronunciationDictionary,
    [switch] $RequireReadOnly
)

$ErrorActionPreference = 'Stop'
$runtimePath = (Resolve-Path -LiteralPath $Bundle).ProviderPath
$executable = Join-Path $runtimePath 'CommentaryWorker.exe'
if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) {
    throw 'The extracted directory must contain CommentaryWorker.exe.'
}
if (-not [Environment]::Is64BitProcess) { throw 'Run this script with 64-bit Windows PowerShell.' }
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this qualification with an ordinary user token.'
}
if (-not $PronunciationDictionary) {
    $bundledDictionary = Join-Path $runtimePath 'pronunciations.example.json'
    if (Test-Path -LiteralPath $bundledDictionary -PathType Leaf) {
        $PronunciationDictionary = $bundledDictionary
    }
}
$manifest = Get-Content -Raw -LiteralPath (Join-Path $runtimePath 'runtime-manifest.json') | ConvertFrom-Json
$requiresPipeExit = $manifest.distribution_status -eq 'internal-technical-integration-candidate'

function Test-Inventory {
    $inventory = @{}
    foreach ($row in Get-Content -LiteralPath (Join-Path $runtimePath 'file-sha256.txt') -Encoding UTF8) {
        if ($row -cnotmatch '^([0-9a-f]{64})  ([^\\:]+)$') { throw 'Malformed distribution inventory.' }
        $relative = $Matches[2]
        if ($relative.Split('/') -contains '..' -or $relative.StartsWith('/') -or $inventory.ContainsKey($relative)) {
            throw 'Invalid inventory path.'
        }
        $inventory[$relative] = $Matches[1]
    }
    $files = @(Get-ChildItem -LiteralPath $runtimePath -File -Force -Recurse)
    if ($files.Count -ne ($inventory.Count + 1)) { throw 'Unexpected installed file count.' }
    foreach ($file in $files) {
        $relative = $file.FullName.Substring($runtimePath.Length + 1).Replace('\', '/')
        if ($relative -eq 'file-sha256.txt') { continue }
        if (-not $inventory.ContainsKey($relative) -or
            (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne $inventory[$relative]) {
            throw "Distribution file failed SHA-256 verification. $relative"
        }
    }
    Write-Output "Verified $($inventory.Count) installed file hashes."
}
if ($RequireReadOnly) {
    $probe = Join-Path $runtimePath ('.write-check-' + [Guid]::NewGuid().ToString('N'))
    try {
        [IO.File]::WriteAllText($probe, 'write check')
    }
    catch [UnauthorizedAccessException] {}
    if (Test-Path -LiteralPath $probe) {
        Remove-Item -LiteralPath $probe
        throw 'The worker installation directory is writable by this account.'
    }
}

$launch = New-Object System.Diagnostics.ProcessStartInfo
$launch.FileName = $executable
$launch.WorkingDirectory = [System.IO.Path]::GetTempPath()
$launch.Arguments = '--cpu-profile balanced'
if ($PronunciationDictionary) {
    $dictionaryPath = (Resolve-Path -LiteralPath $PronunciationDictionary).ProviderPath
    $launch.Arguments += ' --pronunciation-dictionary "' + $dictionaryPath + '"'
}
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
    if ($reply.event -eq 'error' -and $EventName -ne 'error') {
        throw "Worker error $($reply.code). $($reply.message)"
    }
    if ($reply.event -ne $EventName -or $reply.id -ne $RequestId) {
        throw "Unexpected worker reply $($reply.event) for $($reply.id)."
    }
    return $reply
}

function Send-Request($Worker, $Message) {
    $Worker.StandardInput.WriteLine((ConvertTo-Json -InputObject $Message -Compress -Depth 8))
}

function Test-Wave($Worker, $Message) {
    Send-Request $Worker $Message
    $null = Receive-Reply $Worker 'accepted' $Message.id
    $reply = Receive-Reply $Worker 'completed' $Message.id
    $wav = [Convert]::FromBase64String($reply.wav_base64)
    if ($wav.Length -le 44 -or [Text.Encoding]::ASCII.GetString($wav, 0, 4) -ne 'RIFF' -or
        [Text.Encoding]::ASCII.GetString($wav, 8, 4) -ne 'WAVE' -or
        [BitConverter]::ToInt16($wav, 20) -ne 1 -or [BitConverter]::ToInt16($wav, 22) -ne 1 -or
        [BitConverter]::ToInt32($wav, 24) -ne 24000 -or [BitConverter]::ToInt16($wav, 34) -ne 16 -or
        [BitConverter]::ToInt32($wav, 40) -ne ($wav.Length - 44)) {
        throw "Invalid PCM16 WAV for $($Message.id)."
    }
    if (($Message.id -eq 'expressive') -and ($reply.pause_frames[0] -ne 14400)) {
        throw 'Expected a 600 ms pause in the expression probe.'
    }
}

function Test-Endpoints($Worker) {
    $lines = & (Join-Path $env:SystemRoot 'System32/netstat.exe') -ano
    if ($LASTEXITCODE -ne 0) { throw 'Process network endpoint inspection failed.' }
    if (@($lines | Where-Object { $_ -match "^\s*(TCP|UDP)\s+.*\s+$($Worker.Id)\s*$" }).Count) {
        throw 'A network endpoint was attributed to the worker.'
    }
}

function Test-ChildProcesses($Worker) {
    try {
        $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $($Worker.Id)" -ErrorAction Stop)
    }
    catch {
        Write-Warning 'Child process snapshot unavailable. Review the VM process trace separately.'
        return
    }
    if ($children.Count) { throw 'A child process was attributed to the worker.' }
}

function Test-Queue($Worker) {
    $speech = 'The next result has arrived. Please read the full announcement. ' * 35
    Send-Request $Worker @{ id = 'long'; op = 'synthesize'; voice = 'am_michael'; text = $speech }
    $null = Receive-Reply $Worker 'accepted' 'long'
    $wait = [Diagnostics.Stopwatch]::StartNew()
    $poll = 0
    do {
        $poll++
        Send-Request $Worker @{ id = "health-$poll"; op = 'health' }
        $health = Receive-Reply $Worker 'health' "health-$poll"
    } until ($health.active -or $wait.Elapsed.TotalSeconds -gt 5)
    if (-not $health.active) { throw 'The long request did not become active.' }
    Send-Request $Worker @{ id = 'long'; op = 'health' }
    if ((Receive-Reply $Worker 'error' $null).code -ne 'duplicate_id') {
        throw 'The duplicate active request ID was not rejected.'
    }
    foreach ($i in 1..5) {
        Send-Request $Worker @{ id = "q$i"; op = 'synthesize'; voice = 'bm_george'; text = 'Queue validation.' }
    }
    Send-Request $Worker @{ id = 'cancel-queued'; op = 'cancel'; target = 'q4' }
    Send-Request $Worker @{ id = 'cancel-active'; op = 'cancel'; target = 'long' }
    foreach ($i in 1..4) { $null = Receive-Reply $Worker 'accepted' "q$i" }
    if ((Receive-Reply $Worker 'error' 'q5').code -ne 'queue_full') {
        throw 'Expected queue_full when all four waiting slots are occupied.'
    }
    if ((Receive-Reply $Worker 'cancelling' 'cancel-queued').state -ne 'queued') {
        throw 'Expected queued cancellation.'
    }
    $null = Receive-Reply $Worker 'cancelled' 'q4'
    if ((Receive-Reply $Worker 'cancelling' 'cancel-active').state -ne 'active') {
        throw 'Expected active cancellation.'
    }
    $null = Receive-Reply $Worker 'cancelled' 'long'
    foreach ($i in 1..3) { $null = Receive-Reply $Worker 'completed' "q$i" }
    Write-Output 'Validated FIFO completion, queue saturation, and queued and active cancellation.'
}

function Test-Modules($Worker, $InstallPath) {
    $loaded = @{}
    foreach ($module in $Worker.Modules) { $loaded[$module.ModuleName] = $module.FileName }
    foreach ($name in 'coreclr.dll', 'hostfxr.dll', 'hostpolicy.dll', 'onnxruntime.dll', 'uccharan.dll',
        'msvcp140.dll', 'msvcp140_1.dll', 'vcruntime140.dll', 'vcruntime140_1.dll') {
        # Windows may report a short path for a native DLL loaded from a Unicode directory.
        $expected = Get-Item -LiteralPath (Join-Path $InstallPath $name)
        if (-not $loaded.ContainsKey($name) -or $loaded[$name] -ine $expected.FullName) {
            $shell = New-Object -ComObject Scripting.FileSystemObject
            if (-not $loaded.ContainsKey($name) -or $shell.GetFile($loaded[$name]).ShortPath -ine
                $shell.GetFile($expected.FullName).ShortPath) {
                throw "Expected an app-local module for $name."
            }
        }
    }
    if (@($loaded.Keys | Where-Object { $_ -like 'python*' }).Count) {
        throw 'The worker loaded a Python runtime.'
    }
    Write-Output 'Verified nine application-local modules.'
}

function Close-Worker($Worker, $Diagnostics) {
    if (-not $Worker.HasExited) { $Worker.Kill(); $Worker.WaitForExit() }
    $stderr = $Diagnostics.GetAwaiter().GetResult()
    if ($stderr) { [Console]::Error.Write($stderr) }
    $Worker.Dispose()
}

Test-Inventory
$worker = [System.Diagnostics.Process]::Start($launch)
$diagnostics = $worker.StandardError.ReadToEndAsync()
try {
    $null = Receive-Reply $worker 'starting' $null
    $ready = Receive-Reply $worker 'ready' $null
    if ($ready.protocol -ne 1 -or $ready.sample_rate -ne 24000) {
        throw 'Expected protocol v1 and 24 kHz output.'
    }
    Test-Endpoints $worker
    Test-ChildProcesses $worker
    $worker.StandardInput.WriteLine('{"id":"voices","op":"voices"}')
    $catalogue = Receive-Reply $worker 'voices' 'voices'
    $expectedVoices = @(Get-ChildItem -LiteralPath (Join-Path $runtimePath 'models/voices') -Filter '*.bin' |
        ForEach-Object { $_.BaseName } | Sort-Object)
    if ($expectedVoices.Count -ne 28 -or @(Compare-Object $expectedVoices ($catalogue.voices | Sort-Object)).Count) {
        throw 'Expected all 28 bundled English voices.'
    }
    foreach ($voice in $expectedVoices) {
        Test-Wave $worker @{ id = $voice; op = 'synthesize'; voice = $voice; text = 'Ready.' }
    }
    Write-Output 'Validated PCM16 synthesis for all 28 voices.'
    Test-Wave $worker @{ id = 'medium'; op = 'synthesize'; voice = 'af_heart';
        text = ('The next result has arrived. Please read the full announcement. ' * 4) }
    Test-Wave $worker @{ id = 'expressive'; op = 'synthesize'; voice = 'bm_george'; profile = 'dramatic';
        segments = @(@{ text = 'Here is the result.'; pause_after_ms = 600 }, @{ text = 'Welcome!'; speed = 1.1 }) }
    Test-Wave $worker @{ id = 'long-wave'; op = 'synthesize'; voice = 'am_michael';
        text = ('The next result has arrived. Please read the full announcement. ' * 18) }
    Test-Endpoints $worker
    Test-ChildProcesses $worker
    Send-Request $worker @{ id = 'speed'; op = 'synthesize'; voice = 'af_heart'; text = 'Ready.'; speed = 2.1 }
    if ((Receive-Reply $worker 'error' 'speed').code -ne 'invalid_request') {
        throw 'Expected a structured error for an invalid speech rate.'
    }
    if ($PronunciationDictionary) {
        Send-Request $worker @{ id = 'dictionary'; op = 'synthesize'; voice = 'bm_george';
            text = 'Qzxwv.'; include_phonemes = $true }
        $null = Receive-Reply $worker 'accepted' 'dictionary'
        $result = Receive-Reply $worker 'completed' 'dictionary'
        $expected = 'k' + [char]0x02c8 + 'w' + [char]0x026a + 'ks.'
        if ($result.phonemes[0][0] -cne $expected) {
            throw 'The example dictionary pronunciation was not used.'
        }
        $worker.StandardInput.WriteLine('{"invalid":')
        if ((Receive-Reply $worker 'error' $null).code -ne 'invalid_json') {
            throw 'Expected a structured error for malformed JSON.'
        }
        Test-Modules $worker $runtimePath
        Test-Queue $worker
    }
    $worker.StandardInput.WriteLine('{"id":"stop","op":"shutdown"}')
    $null = Receive-Reply $worker 'shutting_down' 'stop'
    $null = Receive-Reply $worker 'stopped' 'stop'
    if (-not $worker.WaitForExit(20000) -or $worker.ExitCode -ne 0) {
        throw 'The worker did not exit successfully.'
    }
}
finally {
    Close-Worker $worker $diagnostics
}

if ($requiresPipeExit) {
    $worker = [Diagnostics.Process]::Start($launch)
    $diagnostics = $worker.StandardError.ReadToEndAsync()
    try {
        $null = Receive-Reply $worker 'starting' $null
        $null = Receive-Reply $worker 'ready' $null
        Send-Request $worker @{ id = 'disconnect'; op = 'synthesize'; voice = 'am_michael'; text = 'Disconnected host.' }
        $null = Receive-Reply $worker 'accepted' 'disconnect'
        $worker.StandardOutput.Close()
        if (-not $worker.WaitForExit(20000) -or $worker.ExitCode -ne 1) {
            throw 'The worker did not handle a closed response pipe with stdin still open.'
        }
        Write-Output 'Validated output-only disconnection.'
    }
    finally {
        Close-Worker $worker $diagnostics
    }
}

$models = Join-Path $launch.WorkingDirectory ([Guid]::NewGuid().ToString('N'))
$onnx = Join-Path $models 'onnx'
$model = Join-Path $onnx 'model.onnx'
$null = [IO.Directory]::CreateDirectory($onnx)
$originalArguments = $launch.Arguments
$launch.Arguments += ' --model-dir "' + $models + '"'
try {
    foreach ($case in 'missing', 'corrupted') {
        if ($case -eq 'corrupted') { [IO.File]::WriteAllText($model, 'Corrupted test graph.') }
        $worker = [Diagnostics.Process]::Start($launch)
        $diagnostics = $worker.StandardError.ReadToEndAsync()
        try {
            $null = Receive-Reply $worker 'starting' $null
            $reply = Receive-Reply $worker 'error' $null
            if ($reply.code -ne 'asset_verification_failed' -or
                -not $worker.WaitForExit(20000) -or $worker.ExitCode -ne 1) {
                throw "The worker failed the $case model check."
            }
        }
        finally {
            Close-Worker $worker $diagnostics
        }
    }
    Write-Output 'Validated missing and corrupted model rejection.'
}
finally {
    $launch.Arguments = $originalArguments
    [IO.File]::Delete($model)
    [IO.Directory]::Delete($onnx)
    [IO.Directory]::Delete($models)
}

if ($PronunciationDictionary) {
    $worker = [System.Diagnostics.Process]::Start($launch)
    $diagnostics = $worker.StandardError.ReadToEndAsync()
    try {
        $null = Receive-Reply $worker 'starting' $null
        $null = Receive-Reply $worker 'ready' $null
        Send-Request $worker @{ id = 'eof'; op = 'synthesize'; voice = 'am_michael'; text = 'Restart verified.' }
        $worker.StandardInput.Close()
        $null = Receive-Reply $worker 'accepted' 'eof'
        $null = Receive-Reply $worker 'completed' 'eof'
        if (-not $worker.WaitForExit(20000) -or $worker.ExitCode -ne 0) {
            throw 'The restarted worker did not drain accepted work and exit on EOF.'
        }
        Write-Output 'Validated restart and stdin disconnection.'
    }
    finally {
        Close-Worker $worker $diagnostics
    }
}
Test-Inventory
