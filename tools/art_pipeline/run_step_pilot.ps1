# Requires Windows PowerShell 5.1 or PowerShell 7; Blender 5.x installed.
# Local entry point for procedural modular stone steps -> shared Blender processor.
[CmdletBinding()]
param(
    [ValidateRange(1, 3)]
    [int]$Count = 1,
    [int]$Seed = 42,
    [string]$BlenderPath = "",
    [ValidateSet("flat_step", "block_step", "broken_slab")]
    [string[]]$OnlyTypes = @(),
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

$runName = "step_pilot_{0}_{1}" -f (Get-Date -Format "yyyyMMdd_HHmmss"), ([guid]::NewGuid().ToString("N").Substring(0, 6))
$runDir = Join-Path $repoRoot ("art\workspace\" + $runName)
New-Item -Path $runDir -ItemType Directory -Force | Out-Null
Write-Host "Stone-step pilot output: $runDir"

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
        Write-Warning "Step failed with code $processExitCode. Summary from log:"
        $interesting = @(Get-Content -LiteralPath $Log |
            Select-String -Pattern '^FAIL:', '^ERROR:', '^AssertionError:', '^Ran [0-9]+ tests', '^FAILED ', '^Traceback' |
            Select-Object -Last 12 | ForEach-Object { $_.Line })
        if ($interesting.Count -eq 0) {
            $interesting = @(Get-Content -LiteralPath $Log -Tail 10)
        }
        foreach ($line in $interesting) {
            $short = [string]$line
            if ($short.Length -gt 280) {
                $short = $short.Substring(0, 280) + "... [truncated; see log]"
            }
            Write-Warning $short
        }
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

$generator = Join-Path $PSScriptRoot "blender\generate_stone_step.py"
$processor = Join-Path $PSScriptRoot "blender\process_static_asset.py"
$stepProfilesPath = Join-Path $PSScriptRoot "config\stone_step_profiles.json"
if (-not (Test-Path -LiteralPath $stepProfilesPath -PathType Leaf)) {
    throw "Stone-step type configuration missing: $stepProfilesPath"
}
$stepProfiles = Get-Content -LiteralPath $stepProfilesPath -Raw -Encoding UTF8 | ConvertFrom-Json
$stepTypes = @("flat_step", "block_step", "broken_slab")
foreach ($stepType in $stepTypes) {
    if (-not $stepProfiles.step_types.PSObject.Properties[$stepType]) {
        throw "Stone-step profile missing: $stepType"
    }
}
foreach ($requiredScript in @($generator, $processor)) {
    if (-not (Test-Path -LiteralPath $requiredScript -PathType Leaf)) {
        throw "Required script not found: $requiredScript"
    }
}

# Keep the original asset IDs and seeds when retrying only failed types.
# E.g. -Count 3 -OnlyTypes flat_step,broken_slab => A001 seed42, A003 seed44.
$runIndices = @(1..$Count | Where-Object {
    ($OnlyTypes.Count -eq 0) -or ($stepTypes[$_ - 1] -in $OnlyTypes)
})
if ($runIndices.Count -eq 0) {
    throw "No selected step types within -Count $Count. Use -Count 3 for broken_slab."
}
Write-Host ("Selected types: " + (($runIndices | ForEach-Object { $stepTypes[$_ - 1] }) -join ", "))
$results = @()
foreach ($i in $runIndices) {
    $assetId = "ENV_STEP_STONE_A{0:D3}" -f $i
    $currentSeed = $Seed + $i - 1
    # Profile defines dimensions and functional top; seed only affects edge wear.
    $stepType = $stepTypes[$i - 1]
    $profile = $stepProfiles.step_types.PSObject.Properties[$stepType].Value
    $targetDims = @($profile.target_dimensions_cm | ForEach-Object { [string]$_ })
    if ($targetDims.Count -ne 3) { throw "Invalid dimensions for $stepType" }
    $assetDir = Join-Path $runDir $assetId
    $rawDir = Join-Path $assetDir "raw"
    $processedDir = Join-Path $assetDir "processed"
    New-Item -Path $rawDir -ItemType Directory -Force | Out-Null

    $assetStart = Get-Date
    $generationStage = Join-Path $assetDir "generation.stage.log"
    $processingStage = Join-Path $assetDir "processing.stage.log"
    $rawObj = Join-Path $rawDir ($assetId + ".obj")
    $generationReport = Join-Path $rawDir ($assetId + ".generation.json")
    $preview = Join-Path $processedDir ("previews\" + $assetId + ".png")
    $report = Join-Path $processedDir ("reports\" + $assetId + ".json")
    $fbx = Join-Path $processedDir ("SM_" + $assetId + ".fbx")
    $blend = Join-Path $processedDir ("SM_" + $assetId + ".blend")

    Write-Host ("[{0}/{1}] Generating {2}: {3} (seed {4})" -f $i, $Count, $assetId, $stepType, $currentSeed)
    try {
        Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
            "--background", "--factory-startup", "--python-exit-code", "3",
            "--python", $generator,
            "--", "--output", $rawObj,
            "--asset-id", $assetId, "--seed", "$currentSeed",
            "--step-type", $stepType, "--checkpoint-file", $generationStage
        ) -Log (Join-Path $assetDir "generation.log")

        Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
            "--background", "--factory-startup", "--python-exit-code", "3",
            "--python", $processor,
            "--", "--input", $rawObj,
            "--asset-id", $assetId, "--output-dir", $processedDir,
            "--preview-resolution", "512",
            "--checkpoint-file", $processingStage,
            "--stone-step-pbr", "--texture-size", "512",
            "--texture-seed", "$currentSeed"
        ) -Log (Join-Path $assetDir "processing.log")

        foreach ($requiredFile in @($rawObj, $generationReport, $preview, $report, $fbx, $blend)) {
            if (-not (Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
                throw "Missing expected output: $requiredFile"
            }
        }
        # A task is not complete unless all six portable PBR PNGs exist.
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
        $generation = Get-Content -LiteralPath $generationReport -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($generation.generator -ne "blender_procedural_stone_step_v1" -or $generation.step_type -ne $stepType) {
            throw "Unexpected stone-step generator metadata: $generationReport"
        }
        if ($generation.metrics.non_manifold_edges -ne 0 -or $generation.metrics.walkable_top_normal_z -lt 0.999) {
            throw "Step mesh failed topology or walkable-top checks: $generationReport"
        }
        if (-not $generation.metrics.dimension_fit) {
            throw "Step geometry target-dimension fit metadata missing: $generationReport"
        }
        $generatedDimensions = @($generation.metrics.dimension_fit.fitted_dimensions_cm)
        if ($generatedDimensions.Count -ne 3) {
            throw "Step generation dimensions missing: $generationReport"
        }
        for ($axis = 0; $axis -lt 3; $axis++) {
            $expected = [double]$targetDims[$axis]
            $generated = [double]$generatedDimensions[$axis]
            if ([Math]::Abs($generated - $expected) -gt 0.1) {
                throw "Step generator output dimension mismatch on axis $axis : expected $expected cm, got $generated cm"
            }
        }
        $qaReport = Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
        $quality = $qaReport.quality_status
        if ($qaReport.metrics.collision_generated -ne $true -or $qaReport.metrics.uv_layers -lt 1) {
            throw "Missing step collision or UVs: $report"
        }
        $actualDims = @($qaReport.metrics.dimensions_cm)
        for ($axis = 0; $axis -lt 3; $axis++) {
            $expected = [double]$targetDims[$axis]
            $actual = [double]$actualDims[$axis]
            if ([Math]::Abs($actual - $expected) -gt ($expected * 0.07)) {
                throw "Step dimension drift exceeds 7 percent on axis $axis : expected $expected cm, got $actual cm. See $report"
            }
        }
        if (-not $qaReport.pbr -or $qaReport.pbr.generator -ne "procedural_uv_maps_v3" -or $qaReport.pbr.surface_preset -ne "stone_step") {
            throw "PBR quality report metadata missing or invalid: $report"
        }
        $results += [pscustomobject]@{
            asset_id = $assetId
            seed = $currentSeed
            step_type = $stepType
            target_dimensions_cm = $targetDims
            status = "READY_FOR_REVIEW"
            automatic_qa = $quality
            preview_path = $preview
            fbx_path = $fbx
            blend_path = $blend
            report_path = $report
            generation_report_path = $generationReport
            texture_paths = $texturePaths
        }
        Write-Host ("  Ready for manual review: " + $preview)
    } catch {
        $failureMessage = $_.Exception.Message
        $lastStage = "NO_STAGE_RECORDED"
        foreach ($stageFile in @($processingStage, $generationStage)) {
            if (Test-Path -LiteralPath $stageFile -PathType Leaf) {
                $lastEntry = Get-Content -LiteralPath $stageFile -Tail 1
                if ($lastEntry) {
                    $lastStage = [string]$lastEntry
                    break
                }
            }
        }
        $localCrashReport = Join-Path $env:TEMP "blender.crash.txt"
        $savedCrash = $null
        if (Test-Path -LiteralPath $localCrashReport -PathType Leaf) {
            $reportInfo = Get-Item -LiteralPath $localCrashReport
            if ($reportInfo.LastWriteTime -ge $assetStart.AddSeconds(-3)) {
                $savedCrash = Join-Path $assetDir "blender.crash.txt"
                Copy-Item -LiteralPath $localCrashReport -Destination $savedCrash -Force
            }
        }
        $results += [pscustomobject]@{
            asset_id = $assetId
            seed = $currentSeed
            step_type = $stepType
            status = "FAILED"
            error = $failureMessage
            last_stage = $lastStage
            crash_report = $savedCrash
            log_directory = $assetDir
        }
        Write-Warning ("Failed: " + $assetId + ". " + $failureMessage)
        Write-Warning ("Last recorded stage: " + $lastStage)
        if ($savedCrash) { Write-Warning ("Blender crash report copied: " + $savedCrash) }
        Write-Warning "Continuing to next selected asset."
    }
}

$summary = Join-Path $runDir "run_summary.json"
$results | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $summary -Encoding UTF8
$failed = @($results | Where-Object { $_.status -eq "FAILED" }).Count
$attempted = $runIndices.Count
# Local offline review page: show the different walkable-step types together.
$cards = @()
foreach ($item in $results) {
    $id = $item.asset_id
    $stepType = $item.step_type
    if ($item.status -eq "READY_FOR_REVIEW") {
        $cards += ('<article><h2>{0} &middot; {1}</h2><img src="{0}/processed/previews/{0}.png" alt="{1} preview"><p>{2}</p><p><a href="{0}/processed/reports/{0}.json">QA report</a></p><p><a href="{0}/processed/textures/T_{0}_BaseColor.png">Combined BaseColor</a> &middot; <a href="{0}/processed/textures/T_{0}_MossMask.png">Moss mask</a> &middot; <a href="{0}/processed/textures/T_{0}_Stone_BaseColor.png">Stone</a> &middot; <a href="{0}/processed/textures/T_{0}_Moss_BaseColor.png">Moss</a> &middot; <a href="{0}/processed/textures/T_{0}_Roughness.png">Roughness</a> &middot; <a href="{0}/processed/textures/T_{0}_Normal_OpenGL.png">Normal</a></p></article>' -f $id, $stepType, $item.automatic_qa)
    } else {
        $cards += ('<article><h2>{0} &middot; {1}</h2><p>FAILED - see logs in asset folder.</p></article>' -f $id, $stepType)
    }
}
$reviewPage = Join-Path $runDir "review.html"
$body = ($cards -join [Environment]::NewLine)
$html = @"
<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>Stone-step pilot v1 review</title>
<style>
body { font-family:system-ui, sans-serif; margin:24px; background:#202524; color:#ebefeb; }
h1 {font-size:22px} .gallery { display:grid; grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:18px }
article { padding:14px; background:#303635; border-radius:12px }
article img { display:block; width:100%; border-radius:8px }
h2 { font-size:16px; overflow-wrap:anywhere } a {color:#a4d8c0}
small {color:#bac7c1}
</style></head>
<body><h1>&#23665;&#35895;&#22346;&#24066; &#183; &#30707;&#38454;&#31867;&#22411;&#23457;&#26680; v1</h1>
<p>&#21333;&#32423;&#24179;&#30707;&#38454; / &#21402;&#37325;&#22359;&#30707;&#38454; / &#30772;&#25439;&#26087;&#30707;&#26495;&#65307;&#20165;&#29992;&#20110;&#31243;&#24207;&#21270;&#21407;&#22411;&#23457;&#26680;&#65292;&#26410;&#36890;&#36807;&#27491;&#24335;&#32654;&#26415;&#25110;&#28216;&#25103;&#20869;&#39564;&#35777;&#12290;</p>
<div class="gallery">$body</div>
<p><small>Blender 5.0 local stone-step preview; no uploaded files or automatic approval.</small></p>
</body></html>
"@
[System.IO.File]::WriteAllText($reviewPage, $html, [System.Text.Encoding]::UTF8)
Write-Host ("Completed {0}/{1}; failed {2}. Summary: {3}" -f ($attempted - $failed), $attempted, $failed, $summary)
Write-Host "Review all preview images together: $reviewPage"
Write-Host "These are prototype stone steps, NOT UE-verified walking surfaces or art-approved assets. No registry status was changed."
if ($failed -gt 0) { exit 1 }
