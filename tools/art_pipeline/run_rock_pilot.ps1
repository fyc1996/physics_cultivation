# Requires Windows PowerShell 5.1 or PowerShell 7; Blender 5.x installed.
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
    # Prefer the user's actual Blender 5.2 installation, then standard 5.2.
    # Both take priority over any stale Blender 5.0 executable on PATH.
    $preferredPaths = @(
        "D:\Blender Foundation\Blender 5.2\blender.exe",
        "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
    )
    foreach ($preferred in $preferredPaths) {
        if (Test-Path -LiteralPath $preferred -PathType Leaf) {
            return (Resolve-Path -LiteralPath $preferred).Path
        }
    }
    $detected = Get-Command "blender.exe" -ErrorAction SilentlyContinue
    if ($detected) { return $detected.Source }
    $legacy = "C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"
    if (Test-Path -LiteralPath $legacy -PathType Leaf) { return $legacy }
    throw "Blender not found. Use -BlenderPath 'C:\path\to\blender.exe' or set BLENDER_EXE."
}

$blenderExe = Find-Blender
Write-Host "Using Blender: $blenderExe"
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
$rockProfilesPath = Join-Path $PSScriptRoot "config\rock_profiles.json"
if (-not (Test-Path -LiteralPath $rockProfilesPath -PathType Leaf)) {
    throw "Rock type configuration missing: $rockProfilesPath"
}
$rockProfiles = Get-Content -LiteralPath $rockProfilesPath -Raw -Encoding UTF8 | ConvertFrom-Json
$rockTypes = @("flat", "block", "upright")
foreach ($rockType in $rockTypes) {
    if (-not $rockProfiles.rock_types.PSObject.Properties[$rockType]) {
        throw "Rock profile missing: $rockType"
    }
}
foreach ($requiredScript in @($generator, $processor)) {
    if (-not (Test-Path -LiteralPath $requiredScript -PathType Leaf)) {
        throw "Required script not found: $requiredScript"
    }
}

$results = @()
for ($i = 1; $i -le $Count; $i++) {
    $assetId = "ENV_ROCK_LARGE_A{0:D3}" -f $i
    $currentSeed = $Seed + $i - 1
    # Type, not seed, determines silhouette. The three names are stable.
    $rockType = $rockTypes[$i - 1]
    $profile = $rockProfiles.rock_types.PSObject.Properties[$rockType].Value
    $targetDims = @($profile.target_dimensions_cm | ForEach-Object { [string]$_ })
    if ($targetDims.Count -ne 3) { throw "Invalid dimensions for $rockType" }
    $assetDir = Join-Path $runDir $assetId
    $rawDir = Join-Path $assetDir "raw"
    $processedDir = Join-Path $assetDir "processed"
    New-Item -Path $rawDir -ItemType Directory -Force | Out-Null

    $rawObj = Join-Path $rawDir ($assetId + ".obj")
    $preview = Join-Path $processedDir ("previews\" + $assetId + ".png")
    $report = Join-Path $processedDir ("reports\" + $assetId + ".json")
    $fbx = Join-Path $processedDir ("SM_" + $assetId + ".fbx")
    $blend = Join-Path $processedDir ("SM_" + $assetId + ".blend")

    Write-Host ("[{0}/{1}] Generating {2}: {3} (seed {4})" -f $i, $Count, $assetId, $rockType, $currentSeed)
    try {
        Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
            "--background", "--factory-startup", "--python-exit-code", "3",
            "--python", $generator,
            "--", "--output", $rawObj,
            "--asset-id", $assetId, "--seed", "$currentSeed",
            "--rock-type", $rockType
        ) -Log (Join-Path $assetDir "generation.log")

        Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
            "--background", "--factory-startup", "--python-exit-code", "3",
            "--python", $processor,
            "--", "--input", $rawObj,
            "--asset-id", $assetId, "--output-dir", $processedDir,
            "--target-dimensions-cm", $targetDims[0], $targetDims[1], $targetDims[2],
            "--preview-resolution", "512",
            "--rock-pbr", "--texture-size", "512",
            "--texture-seed", "$currentSeed"
        ) -Log (Join-Path $assetDir "processing.log")

        foreach ($requiredFile in @($rawObj, $preview, $report, $fbx, $blend)) {
            if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
                throw "Missing expected output: $requiredFile"
            }
        }
        # A task is not complete unless all four portable PBR PNGs exist.
        $textureNames = @(
            "T_${assetId}_Stone_BaseColor.png",
            "T_${assetId}_Moss_BaseColor.png",
            "T_${assetId}_MossMask.png",
            "T_${assetId}_BaseColor.png",
            "T_${assetId}_Roughness.png",
            "T_${assetId}_Normal_OpenGL.png"
        )
        $texturePaths = @($textureNames | ForEach-Object { Join-Path (Join-Path $processedDir "textures") $_ })
        foreach ($texture in $texturePaths) {
            if (-not (Test-Path -LiteralPath $texture -PathType Leaf)) {
                throw "Missing required PBR texture: $texture"
            }
            if ((Get-Item -LiteralPath $texture).Length -le 0) {
                throw "PBR texture file is empty: $texture"
            }
        }
        $qaReport = Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
        $quality = $qaReport.quality_status
        if (-not $qaReport.pbr -or $qaReport.pbr.generator -ne "procedural_uv_maps_v3") {
            throw "PBR quality report metadata missing or invalid: $report"
        }
        $results += [pscustomobject]@{
            asset_id = $assetId
            seed = $currentSeed
            rock_type = $rockType
            target_dimensions_cm = $targetDims
            status = "READY_FOR_REVIEW"
            automatic_qa = $quality
            preview_path = $preview
            fbx_path = $fbx
            blend_path = $blend
            report_path = $report
            texture_paths = $texturePaths
        }
        Write-Host ("  Ready for manual review: " + $preview)
    } catch {
        $results += [pscustomobject]@{
            asset_id = $assetId
            seed = $currentSeed
            rock_type = $rockType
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
# Local offline review page: display the three silhouettes together.
$cards = @()
foreach ($item in $results) {
    $id = $item.asset_id
    $rockType = $item.rock_type
    if ($item.status -eq "READY_FOR_REVIEW") {
        $cards += ('<article><h2>{0} &middot; {1}</h2><img src="{0}/processed/previews/{0}.png" alt="{1} preview"><p>{2}</p><p><a href="{0}/processed/reports/{0}.json">QA report</a></p><p><a href="{0}/processed/textures/T_{0}_BaseColor.png">Combined BaseColor</a> &middot; <a href="{0}/processed/textures/T_{0}_MossMask.png">Moss mask</a> &middot; <a href="{0}/processed/textures/T_{0}_Stone_BaseColor.png">Stone</a> &middot; <a href="{0}/processed/textures/T_{0}_Moss_BaseColor.png">Moss</a> &middot; <a href="{0}/processed/textures/T_{0}_Roughness.png">Roughness</a> &middot; <a href="{0}/processed/textures/T_{0}_Normal_OpenGL.png">Normal</a></p></article>' -f $id, $rockType, $item.automatic_qa)
    } else {
        $cards += ('<article><h2>{0} &middot; {1}</h2><p>FAILED - see logs in asset folder.</p></article>' -f $id, $rockType)
    }
}
$reviewPage = Join-Path $runDir "review.html"
$body = ($cards -join [Environment]::NewLine)
$html = @"
<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>Rock pilot PBR moss-mask v3 review</title>
<style>
body { font-family:system-ui, sans-serif; margin:24px; background:#202524; color:#ebefeb; }
h1 {font-size:22px} .gallery { display:grid; grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:18px }
article { padding:14px; background:#303635; border-radius:12px }
article img { display:block; width:100%; border-radius:8px }
h2 { font-size:16px; overflow-wrap:anywhere } a {color:#a4d8c0}
small {color:#bac7c1}
</style></head>
<body><h1>&#23665;&#35895;&#22346;&#24066; &#183; &#23665;&#30707;&#31867;&#22411;&#23457;&#26680; v3</h1>
<p>&#21351;&#30707; / &#22359;&#30707; / &#31435;&#30707;&#65307;&#20165;&#20026;&#31243;&#24207;&#21270;&#28784;&#30418;&#65292;&#26410;&#36890;&#36807;&#27491;&#24335;&#32654;&#26415;&#23457;&#26680;&#12290;</p>
<div class="gallery">$body</div>
<p><small>Blender 5.0 local batch output; review page is offline and does not upload files.</small></p>
</body></html>
"@
[System.IO.File]::WriteAllText($reviewPage, $html, [System.Text.Encoding]::UTF8)
Write-Host ("Completed {0}/{1}; failed {2}. Summary: {3}" -f ($Count - $failed), $Count, $failed, $summary)
Write-Host "Review all preview images together: $reviewPage"
Write-Host "These are prototype greybox rocks, NOT art-approved assets. No registry status was changed."
if ($failed -gt 0) { exit 1 }
