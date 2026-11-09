# Requires Windows PowerShell 5.1 or PowerShell 7; Blender 5.0 installed.
# Single local entry point for the procedural rock -> static processor pilot.
[CmdletBinding()]
param(
    [ValidateRange(1, 3)]
    [int]$Count = 1,
    [int]$Seed = 42,
    [string]$BlenderPath = "",
    [switch]$RunTests
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

function Find-Blender {
    if ($BlenderPath) {
        if (-not (Test-Path -LiteralPath $BlenderPath -PathType Leaf)) {
            throw "Blender executable not found: $BlenderPath"
        }
        return (Resolve-Path -LiteralPath $BlenderPath).Path
    }
    if ($env:BLENDER_EXE) {
        if (-not (Test-Path -LiteralPath $env:BLENDER_EXE -PathType Leaf)) {
            throw "BLENDER_EXE points to a missing file: $env:BLENDER_EXE"
        }
        return (Resolve-Path -LiteralPath $env:BLENDER_EXE).Path
    }
    $detected = Get-Command "blender.exe" -ErrorAction SilentlyContinue
    if ($detected) { return $detected.Source }
    $default = "C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"
    if (Test-Path -LiteralPath $default -PathType Leaf) { return $default }
    throw "Blender not found. Use -BlenderPath 'C:\path\to\blender.exe' or set BLENDER_EXE."
}

$blenderExe = Find-Blender
& $blenderExe --version | Select-Object -First 1
if ($LASTEXITCODE -ne 0) { throw "Blender --version failed" }

$runName = "rock_pilot_{0}_{1}" -f (Get-Date -Format "yyyyMMdd_HHmmss"), ([guid]::NewGuid().ToString("N").Substring(0, 6))
$runDir = Join-Path $repoRoot ("art\workspace\" + $runName)
New-Item -Path $runDir -ItemType Directory -Force | Out-Null
Write-Host "Rock pilot output: $runDir"

function Invoke-LoggedCommand {
    param([string]$Executable, [string[]]$Arguments, [string]$Log)
    # Native stderr is expected in some Blender builds; use exit code, not
    # PowerShell's stream classification, to decide if a step succeeded.
    $savedPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $Executable @Arguments *> $Log
        $processExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $savedPreference
    }
    if ($processExitCode -ne 0) {
        Write-Warning "Step failed with code $processExitCode. Recent log lines:"
        Get-Content -LiteralPath $Log -Tail 20 | ForEach-Object { Write-Warning "$_" }
        throw "Command failed; inspect $Log"
    }
}

if ($RunTests) {
    $python = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if (-not $python) { throw "Python not found. Install Python or omit -RunTests." }
    $testLog = Join-Path $runDir "registry-tests.log"
    Invoke-LoggedCommand -Executable $python.Source -Arguments @(
        "-m", "unittest", "discover", "-s",
        (Join-Path $repoRoot "tools\art_pipeline\tests"), "-v"
    ) -Log $testLog
    Write-Host "Registry tests passed."
}

$generator = Join-Path $PSScriptRoot "blender\generate_rock.py"
$processor = Join-Path $PSScriptRoot "blender\process_static_asset.py"
foreach ($requiredScript in @($generator, $processor)) {
    if (-not (Test-Path -LiteralPath $requiredScript -PathType Leaf)) {
        throw "Required script not found: $requiredScript"
    }
}

$results = @()
for ($i = 1; $i -le $Count; $i++) {
    $assetId = "ENV_ROCK_LARGE_A{0:D3}" -f $i
    $currentSeed = $Seed + $i - 1
    $assetDir = Join-Path $runDir $assetId
    $rawDir = Join-Path $assetDir "raw"
    $processedDir = Join-Path $assetDir "processed"
    New-Item -Path $rawDir -ItemType Directory -Force | Out-Null

    $rawObj = Join-Path $rawDir ($assetId + ".obj")
    $preview = Join-Path $processedDir ("previews\" + $assetId + ".png")
    $report = Join-Path $processedDir ("reports\" + $assetId + ".json")
    $fbx = Join-Path $processedDir ("SM_" + $assetId + ".fbx")
    $blend = Join-Path $processedDir ("SM_" + $assetId + ".blend")

    Write-Host ("[{0}/{1}] Generating {2} (seed {3})" -f $i, $Count, $assetId, $currentSeed)
    try {
        Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
            "--background", "--factory-startup",
            "--python", $generator,
            "--", "--output", $rawObj,
            "--asset-id", $assetId, "--seed", "$currentSeed"
        ) -Log (Join-Path $assetDir "generation.log")

        Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
            "--background", "--factory-startup",
            "--python", $processor,
            "--", "--input", $rawObj,
            "--asset-id", $assetId, "--output-dir", $processedDir,
            "--target-dimensions-cm", "240", "180", "210",
            "--preview-resolution", "512",
            "--prototype-rock-material"
        ) -Log (Join-Path $assetDir "processing.log")

        foreach ($requiredFile in @($rawObj, $preview, $report, $fbx, $blend)) {
            if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
                throw "Missing expected output: $requiredFile"
            }
        }
        $quality = (Get-Content -LiteralPath $report -Raw | ConvertFrom-Json).quality_status
        $results += [pscustomobject]@{
            asset_id = $assetId
            seed = $currentSeed
            status = "READY_FOR_REVIEW"
            automatic_qa = $quality
            preview_path = $preview
            fbx_path = $fbx
            blend_path = $blend
            report_path = $report
        }
        Write-Host ("  Ready for manual review: " + $preview)
    } catch {
        $results += [pscustomobject]@{
            asset_id = $assetId
            seed = $currentSeed
            status = "FAILED"
            error = $_.Exception.Message
            log_directory = $assetDir
        }
        Write-Warning ("Failed: " + $assetId + ". Continuing to next asset.")
    }
}

$summary = Join-Path $runDir "run_summary.json"
$results | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $summary -Encoding UTF8
$failed = @($results | Where-Object { $_.status -eq "FAILED" }).Count
Write-Host ("Completed {0}/{1}; failed {2}. Summary: {3}" -f ($Count - $failed), $Count, $failed, $summary)
Write-Host "These are prototype greybox rocks, NOT art-approved assets. No registry status was changed."
if ($failed -gt 0) { exit 1 }
