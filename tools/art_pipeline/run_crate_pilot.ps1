# Windows PowerShell 5.1 / PowerShell 7. One selected crate type per run.
# Reuses the established generator -> OBJ -> shared processor -> QA + HTML workflow.
[CmdletBinding()]
param(
    [ValidateSet("ordinary", "reinforced")]
    [string]$CrateType = "ordinary",
    [int]$Seed = 42,
    [string]$BlenderPath = "",
    [string]$ReuseRawRunDir = "",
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
    $preferredPaths = @(
        "D:\Blender Foundation\Blender 5.2\blender.exe",
        "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
    )
    foreach ($preferred in $preferredPaths) {
        if (Test-Path -LiteralPath $preferred -PathType Leaf) {
            return (Resolve-Path -LiteralPath $preferred).Path
        }
    }
    $found = Get-Command "blender.exe" -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    throw "Blender 5.2 not found. Supply -BlenderPath or set BLENDER_EXE."
}

function Invoke-LoggedCommand {
    param([string]$Executable, [string[]]$Arguments, [string]$Log)
    # Blender may produce routine stderr. Exit codes, not stream classes,
    # decide pass/fail. Each phase retains its own complete log.
    $oldPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $Executable @Arguments *> $Log
        $exitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $oldPreference
    }
    if ($exitCode -ne 0) {
        $lines = @(Get-Content -LiteralPath $Log |
            Select-String -Pattern '^FAIL:', '^ERROR:', '^Traceback', 'GENERATION_FAILED', 'ASSET_PROCESSING_FAILED' |
            Select-Object -Last 12 | ForEach-Object { $_.Line })
        if ($lines.Count -eq 0) {
            $lines = @(Get-Content -LiteralPath $Log -Tail 12)
        }
        foreach ($line in $lines) {
            $short = [string]$line
            if ($short.Length -gt 260) { $short = $short.Substring(0, 260) + "... (see log)" }
            Write-Warning $short
        }
        throw "Native command exited $exitCode : $Log"
    }
}

function Assert-NonEmptyFile {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Missing required output file: $Path"
    }
    if ((Get-Item -LiteralPath $Path).Length -le 0) {
        throw "Required output file is empty: $Path"
    }
}

$blenderExe = Find-Blender
Write-Host "Using Blender: $blenderExe"
& $blenderExe --version | Select-Object -First 1
if ($LASTEXITCODE -ne 0) { throw "Blender --version failed" }

$runName = "crate_pilot_{0}_{1}" -f (Get-Date -Format "yyyyMMdd_HHmmss"), ([guid]::NewGuid().ToString("N").Substring(0, 6))
$runDir = Join-Path $repoRoot ("art\workspace\" + $runName)
New-Item -ItemType Directory -Path $runDir -Force | Out-Null
Write-Host "Wooden crate pilot output: $runDir"

if ($RunTests) {
    $python = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if (-not $python) { throw "Python not found; install it or omit -RunTests." }
    Invoke-LoggedCommand -Executable $python.Source -Arguments @(
        "-m", "unittest", "discover", "-s",
        (Join-Path $repoRoot "tools\art_pipeline\tests"), "-v"
    ) -Log (Join-Path $runDir "registry-tests.log")
    Write-Host "Registry and wood-crate contract tests passed."
}

$configFile = Join-Path $PSScriptRoot "config\wood_crate_profiles.json"
$generator = Join-Path $PSScriptRoot "blender\generate_wood_crate.py"
$processor = Join-Path $PSScriptRoot "blender\process_static_asset.py"
foreach ($required in @($configFile, $generator, $processor)) { Assert-NonEmptyFile $required }
$config = Get-Content -LiteralPath $configFile -Raw -Encoding UTF8 | ConvertFrom-Json
if ($config.schema_version -ne 1 -or
    -not $config.crate_types.PSObject.Properties[$CrateType]) {
    throw "Wood-crate pilot profile missing: $CrateType"
}
$p = $config.crate_types.PSObject.Properties[$CrateType].Value
if (-not $p.enabled_for_pilot) { throw "Wood-crate type disabled: $CrateType" }
$assetId = [string]$p.asset_id
$expectedId = if ($CrateType -eq "ordinary") {
    "ENV_CRATE_WOOD_A001"
} else {
    "ENV_CRATE_WOOD_A002"
}
if ($assetId -ne $expectedId) { throw "Unexpected crate profile asset ID" }
$targetDims = @($p.target_dimensions_cm)
if ($targetDims.Count -ne 3) { throw "Wood crate target dimensions missing" }

$assetDir = Join-Path $runDir $assetId
$rawDir = Join-Path $assetDir "raw"
$processedDir = Join-Path $assetDir "processed"
New-Item -Path $rawDir -ItemType Directory -Force | Out-Null
$rawObj = Join-Path $rawDir ($assetId + ".obj")
$generationReport = Join-Path $rawDir ($assetId + ".generation.json")
$preview = Join-Path $processedDir ("previews\" + $assetId + ".png")
$qaFile = Join-Path $processedDir ("reports\" + $assetId + ".json")
$fbx = Join-Path $processedDir ("SM_" + $assetId + ".fbx")
$blend = Join-Path $processedDir ("SM_" + $assetId + ".blend")
$generationStage = Join-Path $assetDir "generation.stage.log"
$processingStage = Join-Path $assetDir "processing.stage.log"
$generationLog = Join-Path $assetDir "generation.log"
$processingLog = Join-Path $assetDir "processing.log"
$textureNames = @(
    "T_${assetId}_BaseColor.png",
    "T_${assetId}_Roughness.png",
    "T_${assetId}_Normal_OpenGL.png"
)
$texturePaths = @($textureNames | ForEach-Object {
    Join-Path (Join-Path $processedDir "textures") $_
})
$start = Get-Date
$status = "FAILED"
$errorMessage = ""
$lastStage = ""
$savedCrash = $null
$automaticQa = ""

try {
    if ($ReuseRawRunDir) {
        # The prior run already passed generator manifold/UV/dimensions QA.
        # Reuse its *actual OBJ bytes* but give processing new output paths.
        # No generator Blender invocation and no overwriting prior artifacts.
        $previousRun = (Resolve-Path -LiteralPath $ReuseRawRunDir).Path
        $oldRawDir = Join-Path (Join-Path $previousRun $assetId) "raw"
        $oldObj = Join-Path $oldRawDir ($assetId + ".obj")
        $oldReport = Join-Path $oldRawDir ($assetId + ".generation.json")
        Assert-NonEmptyFile $oldObj
        Assert-NonEmptyFile $oldReport
        $sourceGeneration = Get-Content -LiteralPath $oldReport -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($sourceGeneration.asset_id -ne $assetId -or
            $sourceGeneration.generator -ne "blender_procedural_wood_crate_v1" -or
            $sourceGeneration.crate_type -ne $CrateType -or
            [int]$sourceGeneration.seed -ne $Seed -or
            $sourceGeneration.metrics.non_manifold_edges -ne 0 -or
            $sourceGeneration.metrics.uv_layers -lt 1) {
            throw "Refusing to reuse raw OBJ: previous generator ID, seed, topology or UV did not match"
        }
        for ($axis = 0; $axis -lt 3; $axis++) {
            if ([Math]::Abs([double]$sourceGeneration.metrics.dimensions_cm[$axis] -
                            [double]$targetDims[$axis]) -gt 0.1) {
                throw "Refusing to reuse source OBJ: generated dimensions mismatch axis $axis"
            }
        }
        Copy-Item -LiteralPath $oldObj -Destination $rawObj -ErrorAction Stop
        Copy-Item -LiteralPath $oldReport -Destination $generationReport -ErrorAction Stop
        $oldHash = (Get-FileHash -LiteralPath $oldObj -Algorithm SHA256).Hash
        $newHash = (Get-FileHash -LiteralPath $rawObj -Algorithm SHA256).Hash
        if ($oldHash -ne $newHash) { throw "Copied OBJ SHA256 does not match the source" }
        "SOURCE_REUSED_FROM $previousRun OBJ_SHA256=$oldHash" |
            Set-Content -LiteralPath $generationStage -Encoding UTF8
        "Generation intentionally skipped: copied $oldObj (SHA256 $oldHash)" |
            Set-Content -LiteralPath $generationLog -Encoding UTF8
        Write-Host "Reusing validated source OBJ; only Blender processing runs: $oldObj"
    } else {
        Write-Host "Generating $assetId $CrateType crate (seed $Seed)..."
        Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
            "--background", "--factory-startup", "--python-exit-code", "3",
            "--python", $generator,
            "--", "--output", $rawObj,
            "--asset-id", $assetId, "--crate-type", $CrateType,
            "--seed", "$Seed", "--checkpoint-file", $generationStage
        ) -Log $generationLog
    }
    Assert-NonEmptyFile $rawObj
    Assert-NonEmptyFile $generationReport

    Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
        "--background", "--factory-startup", "--python-exit-code", "3",
        "--python", $processor,
        "--", "--input", $rawObj,
        "--asset-id", $assetId, "--output-dir", $processedDir,
        "--preview-resolution", "512",
        "--checkpoint-file", $processingStage,
        "--wood-crate-pbr", "--texture-size", "512",
        "--texture-seed", "$Seed"
    ) -Log $processingLog

    foreach ($required in @($preview, $qaFile, $fbx, $blend) + $texturePaths) {
        Assert-NonEmptyFile $required
    }
    $generation = Get-Content -LiteralPath $generationReport -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($generation.generator -ne "blender_procedural_wood_crate_v1" -or
        $generation.crate_type -ne $CrateType -or $generation.asset_id -ne $assetId) {
        throw "Generator report metadata invalid"
    }
    if ($generation.metrics.non_manifold_edges -ne 0 -or $generation.metrics.uv_layers -lt 1) {
        throw "Generated crate has open topology or no wood UV"
    }
    $expectedParts = 4 + 4 * [int]$p.wall_rows + [int]$p.lid_planks + [int]$p.bottom_planks
    $expectedReinforcements = if ($CrateType -eq "reinforced") { 8 } else { 0 }
    $expectedParts += $expectedReinforcements
    if ($generation.metrics.parts -ne $expectedParts -or
        $generation.metrics.reinforcement_parts -ne $expectedReinforcements) {
        throw "Wooden assembly part count mismatch: expected $expectedParts with $expectedReinforcements braces, got $($generation.metrics.parts) parts"
    }
    $qa = Get-Content -LiteralPath $qaFile -Raw -Encoding UTF8 | ConvertFrom-Json
    # Keep strict gates, but report exact failing fields. A combined message
    # concealed whether the old run had a topology, collision, UV, or shader
    # issue and caused avoidable extra Blender generation.
    if ($qa.asset_id -ne $assetId) {
        throw "Crate QA asset_id mismatch: expected $assetId, got $($qa.asset_id)"
    }
    if ($null -eq $qa.metrics.non_manifold_edges -or $qa.metrics.non_manifold_edges -ne 0) {
        throw "Crate QA non_manifold_edges must be 0; got $($qa.metrics.non_manifold_edges)"
    }
    if ($qa.metrics.collision_generated -ne $true) {
        throw "Crate QA collision_generated must be true; got $($qa.metrics.collision_generated)"
    }
    if ($null -eq $qa.metrics.uv_layers -or $qa.metrics.uv_layers -lt 1) {
        throw "Crate QA uv_layers must be >= 1; got $($qa.metrics.uv_layers)"
    }
    if ($null -eq $qa.metrics.materials -or $qa.metrics.materials -lt 1) {
        throw "Crate QA materials must be >= 1; got $($qa.metrics.materials)"
    }
    for ($axis = 0; $axis -lt 3; $axis++) {
        $expected = [double]$targetDims[$axis]
        $generated = [double]$generation.metrics.dimensions_cm[$axis]
        $processed = [double]$qa.metrics.dimensions_cm[$axis]
        if ([Math]::Abs($generated - $expected) -gt 0.1) {
            throw "Generator dimension mismatch axis $axis : $generated vs $expected cm"
        }
        if ([Math]::Abs($processed - $expected) -gt ($expected * 0.07)) {
            throw "Processed crate dimension drift exceeds 7 percent on axis $axis : $processed vs $expected cm"
        }
    }
    if (-not $qa.pbr -or $qa.pbr.generator -ne "procedural_wood_uv_atlas_v2" -or
        $qa.pbr.surface_preset -ne "wood_crate" -or $qa.pbr.variation_tiles -ne 4 -or
        $qa.pbr.visual_preset -ne "matte_aged_wood_review_v2" -or
        [Math]::Abs([double]$qa.pbr.normal_strength - 0.55) -gt 0.001) {
        throw "Unexpected wood PBR generator or material preset"
    }
    foreach ($mapKey in @("base_color", "roughness", "normal_opengl")) {
        if (-not $qa.pbr.files.PSObject.Properties[$mapKey]) {
            throw "Missing PBR output entry: $mapKey"
        }
    }
    if (-not $qa.metrics.mesh_cleanup -or
        $qa.metrics.mesh_cleanup.merge_by_distance_applied -ne $false) {
        throw "Crate cleanup unexpectedly welded separate timber shells"
    }
    if ($qa.metrics.mesh_cleanup.non_manifold_after_cleanup -ne 0) {
        throw "Crate cleanup QA still has non-manifold edges"
    }
    if ($qa.quality_status -notin @("REVIEW_REQUIRED", "PASS")) {
        throw "Unexpected processor quality status"
    }
    $automaticQa = [string]$qa.quality_status
    $status = "READY_FOR_REVIEW"
    Write-Host "Wood crate generated; automated QA checked. Preview: $preview"
} catch {
    $errorMessage = $_.Exception.Message
    foreach ($stageFile in @($processingStage, $generationStage)) {
        if (Test-Path -LiteralPath $stageFile -PathType Leaf) {
            $line = Get-Content -LiteralPath $stageFile -Tail 1
            if ($line) { $lastStage = [string]$line; break }
        }
    }
    if (-not $lastStage) { $lastStage = "NO_STAGE_RECORDED" }
    $crash = Join-Path $env:TEMP "blender.crash.txt"
    if (Test-Path -LiteralPath $crash -PathType Leaf) {
        if ((Get-Item -LiteralPath $crash).LastWriteTime -ge $start.AddSeconds(-3)) {
            $savedCrash = Join-Path $assetDir "blender.crash.txt"
            Copy-Item -LiteralPath $crash -Destination $savedCrash -Force
        }
    }
    Write-Warning ("Wood crate FAILED: " + $errorMessage)
    Write-Warning ("Last stage: " + $lastStage)
}

$result = [pscustomobject]@{
    asset_id = $assetId
    crate_type = $CrateType
    seed = $Seed
    reuse_raw_run_dir = $ReuseRawRunDir
    target_dimensions_cm = $targetDims
    status = $status
    automatic_qa = $automaticQa
    error = $errorMessage
    last_stage = $lastStage
    crash_report = $savedCrash
    preview_path = $preview
    fbx_path = $fbx
    blend_path = $blend
    qa_report_path = $qaFile
    generation_report_path = $generationReport
    texture_paths = $texturePaths
    logs = @($generationLog, $processingLog)
}
$summary = Join-Path $runDir "run_summary.json"
ConvertTo-Json -InputObject @($result) -Depth 7 | Set-Content -LiteralPath $summary -Encoding UTF8

# Offline HTML works from file:// without scripts or remote CDNs.
$review = Join-Path $runDir "review.html"
$variantLabel = if ($CrateType -eq "reinforced") { "加固储物木箱 A002" } else { "普通木箱 A001" }
$dimensionText = "{0} x {1} x {2} cm" -f $targetDims[0], $targetDims[1], $targetDims[2]
$reviewFocus = if ($CrateType -eq "reinforced") {
    "Review the front X braces, side diagonal braces, lid cross cleats, wood grain and whether the reinforced construction looks structural and restrained."
} else {
    "Review ordinary-crate silhouette, plank seams, longitudinal grain and bevel wear."
}
if ($status -eq "READY_FOR_REVIEW") {
    $card = @"
<article><h2>$assetId &middot; $CrateType</h2>
<img src="$assetId/processed/previews/$assetId.png" alt="Wooden crate preview">
<p>Automatic QA: $automaticQa. This is not a human or UE5 approval.</p>
<p><a href="$assetId/processed/reports/$assetId.json">QA report</a> &middot;
<a href="$assetId/raw/$assetId.generation.json">Generation report</a></p>
<p><a href="$assetId/processed/textures/T_${assetId}_BaseColor.png">Wood BaseColor</a> &middot;
<a href="$assetId/processed/textures/T_${assetId}_Roughness.png">Roughness</a> &middot;
<a href="$assetId/processed/textures/T_${assetId}_Normal_OpenGL.png">Normal OpenGL</a></p>
</article>
"@
} else {
    $card = "<article><h2>$assetId &middot; $CrateType</h2><p>FAILED. Inspect generation.log, processing.log and run_summary.json.</p></article>"
}
$html = @"
<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Wood crate prototype review</title>
<style>body{font-family:system-ui,sans-serif;background:#202524;color:#e9ede9;margin:24px;max-width:900px}
h1{font-size:24px}article{background:#303735;padding:18px;border-radius:12px}
img{width:100%;max-width:650px;display:block;border-radius:8px}
a{color:#afd7c0}small{color:#c4cbc6}</style></head>
<body><h1>$variantLabel &#183; 离线原型审核</h1>
<p>$CrateType ($dimensionText). $reviewFocus</p>
$card
<p><small>Local Blender preview only. Not HUMAN_APPROVED, not UE_IMPORTED, and not
IN_GAME_VERIFIED. A001's visual prototype pass does not imply UE5 approval.</small></p>
</body></html>
"@
[System.IO.File]::WriteAllText($review, $html, [System.Text.Encoding]::UTF8)
Write-Host "Run summary: $summary"
Write-Host "Offline review page: $review"
Write-Host "No asset registry state changed; UE5 and visual approval remain pending."
if ($status -eq "FAILED") { exit 1 }
