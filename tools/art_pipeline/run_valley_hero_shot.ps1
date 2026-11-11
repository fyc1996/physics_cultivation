# One-shot Blender 5.2.3 Hero Shot from the user's valley market A001 art target.
# Produces an isolated same-camera blockout, upgraded hero render, editable
# BLEND, and 15 geometry FBX candidates under existing P0 identifiers.
# This is NOT final asset or Unreal approval. Windows PowerShell 5.1/7.
[CmdletBinding()]
param(
    [string]$BlenderPath = "D:\Blender Foundation\Blender 5.2\blender.exe",
    [int]$Resolution = 960,
    [string]$ReferenceImage = "",
    [switch]$Cycles,
    [switch]$RunTests,
    [switch]$SkipExport,
    [switch]$NoOpenReview
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$scriptPath = Join-Path $PSScriptRoot "blender\valley_hero_shot.py"
$testPath = Join-Path $PSScriptRoot "tests\test_valley_hero_shot.py"
if (-not (Test-Path -LiteralPath $BlenderPath -PathType Leaf)) {
    throw "Blender not found at $BlenderPath"
}
if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) {
    throw "Hero scene builder missing: $scriptPath"
}
if ($Resolution -lt 512 -or $Resolution -gt 2048) {
    throw "Resolution must be 512..2048"
}
$runStamp = Get-Date -Format "yyyyMMdd_HHmmss"
$unique = [guid]::NewGuid().ToString("N").Substring(0, 6)
$out = Join-Path $root "art\workspace\valley_hero_shot_a001\$($runStamp)_$unique"
New-Item -ItemType Directory -Force -Path $out | Out-Null
if ($RunTests) {
    $python = Get-Command "python.exe" -ErrorAction Stop
    $testDir = Join-Path $PSScriptRoot "tests"
    $testLog = Join-Path $out "contracts.log"
    $stdoutLog = Join-Path $out "contracts.stdout.log"
    $stderrLog = Join-Path $out "contracts.stderr.log"

    # Windows PowerShell 5.1 can promote native stderr to a terminating
    # NativeCommandError when ErrorActionPreference is Stop. unittest writes
    # its verbose progress to stderr, even when every test succeeds.
    # Start-Process captures the two native streams as files and gives us an
    # ordinary process ExitCode, avoiding PowerShell's native-stream adapter.
    $testArguments = @(
        "-m",
        "unittest",
        "discover",
        "-s",
        ('"{0}"' -f $testDir),
        "-p",
        "test_valley_hero_shot.py",
        "-v"
    )
    $startTest = @{
        FilePath = $python.Source
        ArgumentList = $testArguments
        WorkingDirectory = $root
        NoNewWindow = $true
        Wait = $true
        PassThru = $true
        RedirectStandardOutput = $stdoutLog
        RedirectStandardError = $stderrLog
    }
    $testProcess = Start-Process @startTest

    $testLines = @()
    $testLines += "=== STDOUT ==="
    if (Test-Path -LiteralPath $stdoutLog) {
        $testLines += Get-Content -LiteralPath $stdoutLog
    }
    $testLines += "=== STDERR ==="
    if (Test-Path -LiteralPath $stderrLog) {
        $testLines += Get-Content -LiteralPath $stderrLog
    }
    $testLines | Set-Content -LiteralPath $testLog -Encoding UTF8

    if ($testProcess.ExitCode -ne 0) {
        Get-Content -LiteralPath $testLog -Tail 40 |
            ForEach-Object { Write-Warning $_ }
        throw "Hero scene static tests failed (exit code $($testProcess.ExitCode)); see $testLog"
    }

    Write-Host "Hero scene source and asset-budget contracts passed."
}
if ($ReferenceImage -ne "" -and
    -not (Test-Path -LiteralPath $ReferenceImage -PathType Leaf)) {
    throw "Reference image missing: $ReferenceImage"
}
$blenderLog = Join-Path $out "blender.log"
$blenderStdoutLog = Join-Path $out "blender.stdout.log"
$blenderStderrLog = Join-Path $out "blender.stderr.log"

# Do not invoke Blender as a native PowerShell pipeline command. Blender
# writes its Python traceback to stderr; Windows PowerShell 5.1 combined with
# ErrorActionPreference=Stop can throw NativeCommandError before the real
# process exit code and complete traceback are handled.
$blenderArguments = @(
    "--background",
    "--factory-startup",
    "--python-exit-code",
    "3",
    "--python",
    ('"{0}"' -f $scriptPath),
    "--",
    "--output",
    ('"{0}"' -f $out),
    "--resolution",
    [string]$Resolution
)
if ($Cycles) { $blenderArguments += "--cycles" }
if ($SkipExport) { $blenderArguments += "--skip-export" }
if ($ReferenceImage -ne "") {
    $blenderArguments += @("--reference-image", ('"{0}"' -f $ReferenceImage))
}

$startBlender = @{
    FilePath = $BlenderPath
    ArgumentList = $blenderArguments
    WorkingDirectory = $root
    NoNewWindow = $true
    PassThru = $true
    RedirectStandardOutput = $blenderStdoutLog
    RedirectStandardError = $blenderStderrLog
}
Write-Host "Building same-camera whitebox and reference-led Hero Shot..."
$blenderProcess = Start-Process @startBlender
Write-Host "Blender process started (PID $($blenderProcess.Id)); live stage output follows."

# Stream newly appended log lines while Blender is working. PowerShell 5.1
# must not consume Blender as a native pipeline because stderr is redirected.
$stdoutSeen = 0
$stderrSeen = 0
$startedAt = Get-Date
$lastHeartbeat = $startedAt
while ($true) {
    Start-Sleep -Seconds 2
    $blenderProcess.Refresh()

    if (Test-Path -LiteralPath $blenderStdoutLog) {
        $stdoutLines = @(Get-Content -LiteralPath $blenderStdoutLog)
        if ($stdoutLines.Count -gt $stdoutSeen) {
            for ($i = $stdoutSeen; $i -lt $stdoutLines.Count; $i++) {
                Write-Host $stdoutLines[$i]
            }
            $stdoutSeen = $stdoutLines.Count
        }
    }
    if (Test-Path -LiteralPath $blenderStderrLog) {
        $stderrLines = @(Get-Content -LiteralPath $blenderStderrLog)
        if ($stderrLines.Count -gt $stderrSeen) {
            for ($i = $stderrSeen; $i -lt $stderrLines.Count; $i++) {
                Write-Host "[BLENDER STDERR] $($stderrLines[$i])"
            }
            $stderrSeen = $stderrLines.Count
        }
    }

    if ($blenderProcess.HasExited) { break }

    if (((Get-Date) - $lastHeartbeat).TotalSeconds -ge 15) {
        $elapsed = [math]::Round(((Get-Date) - $startedAt).TotalMinutes, 1)
        $active = Get-Process -Id $blenderProcess.Id -ErrorAction SilentlyContinue
        if ($active) {
            Write-Host ("[RUNNER] Blender still active; elapsed {0} min; CPU {1}s; RAM {2} MB" -f
                $elapsed, [math]::Round($active.CPU, 1),
                [math]::Round($active.WorkingSet64 / 1MB))
        } else {
            Write-Host ("[RUNNER] Waiting for Blender process exit; elapsed {0} min" -f $elapsed)
        }
        $lastHeartbeat = Get-Date
    }
}

$blenderProcess.Refresh()
$blenderLines = @()
$blenderLines += "=== BLENDER STDOUT ==="
if (Test-Path -LiteralPath $blenderStdoutLog) {
    $blenderLines += Get-Content -LiteralPath $blenderStdoutLog
}
$blenderLines += "=== BLENDER STDERR ==="
if (Test-Path -LiteralPath $blenderStderrLog) {
    $blenderLines += Get-Content -LiteralPath $blenderStderrLog
}
$blenderLines | Set-Content -LiteralPath $blenderLog -Encoding UTF8

if ($blenderProcess.ExitCode -ne 0) {
    Get-Content -LiteralPath $blenderLog -Tail 80 |
        ForEach-Object { Write-Warning $_ }
    throw "Blender exited $($blenderProcess.ExitCode); full log: $blenderLog"
}
$required = @(
    (Join-Path $out "01_blockout.png"),
    (Join-Path $out "02_hero.png"),
    (Join-Path $out "scene_hero.blend"),
    (Join-Path $out "run_summary.json"),
    (Join-Path $out "review.html"),
    (Join-Path $out "valley_hero_a001_review_bundle.zip")
)
foreach ($candidate in $required) {
    if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
        throw "Required Hero Shot output missing: $candidate"
    }
    if ((Get-Item -LiteralPath $candidate).Length -le 0) {
        throw "Required Hero Shot output empty: $candidate"
    }
}
$review = Join-Path $out "review.html"
Write-Host "A001 Hero Shot review: $review"
Write-Host "A001 editable Blender scene: $(Join-Path $out 'scene_hero.blend')"
Write-Host "ONE-FILE upload: $(Join-Path $out 'valley_hero_a001_review_bundle.zip')"
Write-Host "No P0 registry state changed; UE5 and render-quality approval pending."
if (-not $NoOpenReview) {
    Start-Process -FilePath $review
}
