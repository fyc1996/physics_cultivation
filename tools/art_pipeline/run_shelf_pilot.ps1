# Windows PowerShell 5.1 / PowerShell 7. One P0 wooden market shelf per run.
# Procedural Blender generator -> shared static processor -> strict QA + offline HTML.
[CmdletBinding()]
param(
    [int]$Seed = 42,
    [string]$BlenderPath = "",
    [switch]$RunTests
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

function Find-Blender {
    if ($BlenderPath) {
        if (-not (Test-Path -LiteralPath $BlenderPath -PathType Leaf)) { throw "Blender executable not found: $BlenderPath" }
        return (Resolve-Path -LiteralPath $BlenderPath).Path
    }
    if ($env:BLENDER_EXE) {
        if (-not (Test-Path -LiteralPath $env:BLENDER_EXE -PathType Leaf)) { throw "BLENDER_EXE points to a missing file: $env:BLENDER_EXE" }
        return (Resolve-Path -LiteralPath $env:BLENDER_EXE).Path
    }
    $preferredPaths = @(
        "D:\Blender Foundation\Blender 5.2\blender.exe",
        "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
    )
    foreach ($preferred in $preferredPaths) {
        if (Test-Path -LiteralPath $preferred -PathType Leaf) { return (Resolve-Path -LiteralPath $preferred).Path }
    }
    $found = Get-Command "blender.exe" -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    throw "Blender 5.2 not found. Supply -BlenderPath or set BLENDER_EXE."
}

function Invoke-LoggedCommand {
    param([string]$Executable, [string[]]$Arguments, [string]$Log)
    $oldPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        & $Executable @Arguments *> $Log
        $exitCode = $LASTEXITCODE
    } finally { $ErrorActionPreference = $oldPreference }
    if ($exitCode -ne 0) {
        $lines = @(Get-Content -LiteralPath $Log |
            Select-String -Pattern '^FAIL:', '^ERROR:', '^Traceback',
                'WOOD_SHELF_GENERATION_FAILED', 'ASSET_PROCESSING_FAILED' |
            Select-Object -Last 12 | ForEach-Object { $_.Line })
        if ($lines.Count -eq 0) { $lines = @(Get-Content -LiteralPath $Log -Tail 12) }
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
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Missing required output file: $Path" }
    if ((Get-Item -LiteralPath $Path).Length -le 0) { throw "Required output file is empty: $Path" }
}

$blenderExe = Find-Blender
Write-Host "Using Blender: $blenderExe"
& $blenderExe --version | Select-Object -First 1
if ($LASTEXITCODE -ne 0) { throw "Blender --version failed" }

$runName = "shelf_pilot_{0}_{1}" -f (Get-Date -Format "yyyyMMdd_HHmmss"), ([guid]::NewGuid().ToString("N").Substring(0, 6))
$runDir = Join-Path $repoRoot ("art\workspace\" + $runName)
New-Item -ItemType Directory -Path $runDir -Force | Out-Null
Write-Host "Wood shelf pilot output: $runDir"

if ($RunTests) {
    $python = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if (-not $python) { throw "Python not found; install it or omit -RunTests." }
    Invoke-LoggedCommand -Executable $python.Source -Arguments @(
        "-m", "unittest", "discover", "-s",
        (Join-Path $repoRoot "tools\art_pipeline\tests"), "-v"
    ) -Log (Join-Path $runDir "registry-tests.log")
    Write-Host "Registry, crate and wood-shelf contract tests passed."
}

$configFile = Join-Path $PSScriptRoot "config\wood_shelf_profiles.json"
$generator = Join-Path $PSScriptRoot "blender\generate_wood_shelf.py"
$processor = Join-Path $PSScriptRoot "blender\process_static_asset.py"
$woodMaterial = Join-Path $PSScriptRoot "blender\wood_pbr.py"
foreach ($required in @($configFile, $generator, $processor, $woodMaterial)) { Assert-NonEmptyFile $required }
$config = Get-Content -LiteralPath $configFile -Raw -Encoding UTF8 | ConvertFrom-Json
if ($config.schema_version -ne 1 -or -not $config.profiles.PSObject.Properties["market_display"]) {
    throw "Wood shelf market_display profile missing"
}
$p = $config.profiles.market_display
if (-not $p.enabled_for_pilot) { throw "Wood shelf pilot profile is disabled" }
$assetId = [string]$p.asset_id
if ($assetId -ne "ENV_SHELF_MARKET_A001") { throw "Unexpected wood shelf asset ID: $assetId" }
$targetDims = @($p.target_dimensions_cm)
if ($targetDims.Count -ne 3) { throw "Wood shelf target dimensions missing" }

# The registry is local/append-only and is intentionally not mutated by a
# preview run. If it exists, capture the latest matching state and validate
# its dimensions; this pilot never silently creates or approves a registry row.
$registryPath = Join-Path $repoRoot "art\manifests\asset_registry.jsonl"
$registryStatus = "NOT_REGISTERED"
if (Test-Path -LiteralPath $registryPath -PathType Leaf) {
    $registryRecords = @(Get-Content -LiteralPath $registryPath -Encoding UTF8 |
        Where-Object { $_.Trim() } | ForEach-Object { $_ | ConvertFrom-Json })
    $matchingRecords = @($registryRecords | Where-Object { $_.asset_id -eq $assetId })
    if ($matchingRecords.Count -gt 0) {
        $latestRecord = $matchingRecords[-1]
        if ($latestRecord.dimensions_cm) {
            for ($axis = 0; $axis -lt 3; $axis++) {
                if ([Math]::Abs([double]$latestRecord.dimensions_cm[$axis] - [double]$targetDims[$axis]) -gt 0.1) {
                    throw "Local registry dimensions conflict with $assetId on axis $axis"
                }
            }
        }
        $registryStatus = [string]$latestRecord.status
    }
}

$assetDir = Join-Path $runDir $assetId
$rawDir = Join-Path $assetDir "raw"
$processedDir = Join-Path $assetDir "processed"
New-Item -Path $rawDir -ItemType Directory -Force | Out-Null
$rawObj = Join-Path $rawDir ($assetId + ".obj")
$generationReport = Join-Path $rawDir ($assetId + ".generation.json")
$preview = Join-Path $processedDir ("previews\" + $assetId + ".png")
$previewBack = Join-Path $processedDir ("previews\" + $assetId + "_Back.png")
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
$texturePaths = @($textureNames | ForEach-Object { Join-Path (Join-Path $processedDir "textures") $_ })
$start = Get-Date
$status = "FAILED"
$errorMessage = ""
$lastStage = ""
$savedCrash = $null
$automaticQa = ""

try {
    Write-Host "Generating $assetId three-tier market shelf (seed $Seed)..."
    Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
        "--background", "--factory-startup", "--python-exit-code", "3",
        "--python", $generator,
        "--", "--output", $rawObj,
        "--asset-id", $assetId, "--shelf-type", "market_display",
        "--seed", "$Seed", "--checkpoint-file", $generationStage
    ) -Log $generationLog
    Assert-NonEmptyFile $rawObj
    Assert-NonEmptyFile $generationReport

    Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
        "--background", "--factory-startup", "--python-exit-code", "3",
        "--python", $processor,
        "--", "--input", $rawObj,
        "--asset-id", $assetId, "--output-dir", $processedDir,
        "--preview-resolution", "512", "--preview-back-view",
        "--checkpoint-file", $processingStage,
        "--wood-pbr", "--wood-surface-preset", "wood_prop",
        "--texture-size", "512", "--texture-seed", "$Seed"
    ) -Log $processingLog

    foreach ($required in @($preview, $previewBack, $qaFile, $fbx, $blend) + $texturePaths) { Assert-NonEmptyFile $required }
    $generation = Get-Content -LiteralPath $generationReport -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($generation.generator -ne "blender_procedural_wood_shelf_v1" -or
        $generation.shelf_type -ne "market_display" -or
        $generation.asset_id -ne $assetId -or [int]$generation.seed -ne $Seed) {
        throw "Wood shelf generator report metadata invalid"
    }
    if ($generation.metrics.non_manifold_edges -ne 0 -or $generation.metrics.uv_layers -lt 1) {
        throw "Generated wood shelf has open topology or no longitudinal UV"
    }
    $levelCount = @($p.shelf_levels_cm).Count
    $expectedSupportRails = 4 * $levelCount
    $expectedShelfBoards = $levelCount * [int]$p.boards_per_shelf
    $expectedParts = 4 + $expectedSupportRails + $expectedShelfBoards + 4 + 4
    if ($generation.metrics.parts -ne $expectedParts -or
        $generation.metrics.uprights -ne 4 -or
        $generation.metrics.shelf_levels -ne $levelCount -or
        $generation.metrics.boards_per_shelf -ne [int]$p.boards_per_shelf -or
        $generation.metrics.shelf_support_rails -ne $expectedSupportRails -or
        $generation.metrics.shelf_boards -ne $expectedShelfBoards -or
        $generation.metrics.top_frame_rails -ne 4 -or
        $generation.metrics.braces -ne 4) {
        throw "Wood shelf assembly count mismatch: expected $expectedParts pieces with 4 braces"
    }
    for ($axis = 0; $axis -lt 3; $axis++) {
        $expected = [double]$targetDims[$axis]
        $generated = [double]$generation.metrics.dimensions_cm[$axis]
        if ([Math]::Abs($generated - $expected) -gt 0.1) {
            throw "Generated shelf dimension mismatch axis $axis : $generated vs $expected cm"
        }
    }

    $qa = Get-Content -LiteralPath $qaFile -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($qa.asset_id -ne $assetId) { throw "Shelf QA asset_id mismatch: expected $assetId, got $($qa.asset_id)" }
    if ($null -eq $qa.metrics.non_manifold_edges -or $qa.metrics.non_manifold_edges -ne 0) {
        throw "Shelf QA non_manifold_edges must be 0; got $($qa.metrics.non_manifold_edges)"
    }
    if ($qa.metrics.collision_generated -ne $true) { throw "Shelf QA collision_generated must be true" }
    if ($null -eq $qa.metrics.uv_layers -or $qa.metrics.uv_layers -lt 1) { throw "Shelf QA uv_layers must be >= 1" }
    if ($null -eq $qa.metrics.materials -or $qa.metrics.materials -lt 1) { throw "Shelf QA materials must be >= 1" }
    for ($axis = 0; $axis -lt 3; $axis++) {
        $expected = [double]$targetDims[$axis]
        $processed = [double]$qa.metrics.dimensions_cm[$axis]
        if ([Math]::Abs($processed - $expected) -gt ($expected * 0.07)) {
            throw "Processed shelf dimension drift exceeds 7 percent on axis $axis : $processed vs $expected cm"
        }
    }
    if (-not $qa.pbr -or $qa.pbr.generator -ne "procedural_wood_uv_atlas_v2" -or
        $qa.pbr.surface_preset -ne "wood_prop" -or $qa.pbr.variation_tiles -ne 4 -or
        $qa.pbr.visual_preset -ne "matte_aged_wood_review_v2" -or
        [Math]::Abs([double]$qa.pbr.normal_strength - 0.55) -gt 0.001) {
        throw "Unexpected wood prop PBR generator or material preset"
    }
    foreach ($mapKey in @("base_color", "roughness", "normal_opengl")) {
        if (-not $qa.pbr.files.PSObject.Properties[$mapKey]) { throw "Missing wood PBR output entry: $mapKey" }
    }
    if (-not $qa.metrics.mesh_cleanup -or $qa.metrics.mesh_cleanup.merge_by_distance_applied -ne $false) {
        throw "Wood shelf cleanup unexpectedly welded independent timber shells"
    }
    if ($qa.metrics.mesh_cleanup.non_manifold_after_cleanup -ne 0) {
        throw "Wood shelf cleanup still has non-manifold edges"
    }
    if ($qa.quality_status -notin @("REVIEW_REQUIRED", "PASS")) {
        throw "Unexpected shelf processor quality status: $($qa.quality_status)"
    }
    $automaticQa = [string]$qa.quality_status
    $status = "READY_FOR_REVIEW"
    Write-Host "Wood shelf generated; automated QA gates passed. Preview: $preview"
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
    Write-Warning ("Wood shelf FAILED: " + $errorMessage)
    Write-Warning ("Last stage: " + $lastStage)
}

$result = [pscustomobject]@{
    asset_id = $assetId
    shelf_type = "market_display"
    seed = $Seed
    registry_status = $registryStatus
    target_dimensions_cm = $targetDims
    status = $status
    automatic_qa = $automaticQa
    error = $errorMessage
    last_stage = $lastStage
    crash_report = $savedCrash
    preview_path = $preview
    preview_back_path = $previewBack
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
$dimensionText = "{0} x {1} x {2} cm" -f $targetDims[0], $targetDims[1], $targetDims[2]
if ($status -eq "READY_FOR_REVIEW") {
    $card = @"
<article><h2>$assetId &middot; &#19977;&#23618;&#26408;&#21046;&#38472;&#21015;&#36135;&#26550;</h2>
<div class="views">
<img src="$assetId/processed/previews/$assetId.png" alt="Front three-quarter view of wooden market shelf">
<img src="$assetId/processed/previews/$($assetId)_Back.png" alt="Rear three-quarter view showing X bracing">
</div>
<p>Automatic QA: $automaticQa. This is a local prototype review, not HUMAN_APPROVED or UE5 approval.</p>
<p><a href="$assetId/processed/reports/$assetId.json">QA report</a> &middot;
<a href="$assetId/raw/$assetId.generation.json">Generation report</a></p>
<p><a href="$assetId/processed/textures/T_${assetId}_BaseColor.png">Wood BaseColor</a> &middot;
<a href="$assetId/processed/textures/T_${assetId}_Roughness.png">Roughness</a> &middot;
<a href="$assetId/processed/textures/T_${assetId}_Normal_OpenGL.png">Normal OpenGL</a></p>
</article>
"@
} else {
    $card = "<article><h2>$assetId &middot; &#19977;&#23618;&#26408;&#21046;&#38472;&#21015;&#36135;&#26550;</h2><p>FAILED. Inspect generation.log, processing.log and run_summary.json.</p></article>"
}
$html = @"
<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Market wooden shelf prototype review</title>
<style>body{font-family:system-ui,sans-serif;background:#202524;color:#e9ede9;margin:24px;max-width:900px}
h1{font-size:24px}article{background:#303735;padding:18px;border-radius:12px}
img{width:100%;max-width:650px;display:block;border-radius:8px}.views{display:grid;grid-template-columns:1fr;gap:16px}
a{color:#afd7c0}small{color:#c4cbc6}</style></head>
<body><h1>&#22346;&#24066;&#36135;&#26550; A001 &middot; &#31163;&#32447;&#21407;&#22411;&#23457;&#26680;</h1>
<p>&#19977;&#23618;&#24320;&#25918;&#24335;&#26408;&#21046;&#38472;&#21015;&#26550;&#65288;$($dimensionText)&#65289;&#12290;&#26816;&#26597;&#19977;&#23618;&#25215;&#26495;&#12289;&#21069;&#26041;&#21462;&#25918;&#31354;&#38388;&#12289;
&#21518;&#37096; X &#24418;&#31283;&#23450;&#25745;&#12289;&#20391;&#38754;&#26012;&#25745;&#12289;&#26408;&#32441;&#26041;&#21521;&#21644;&#25972;&#20307;&#37325;&#24515;&#12290;&#39029;&#38754;&#25552;&#20379;&#27491;&#38754;&#19982;&#32972;&#38754;&#20004;&#24352;&#39044;&#35272;&#12290;</p>
$card
<p><small>Local Blender preview only. Not HUMAN_APPROVED, not UE_IMPORTED, and not
IN_GAME_VERIFIED. Registry state was not changed by this pilot.</small></p>
</body></html>
"@
[System.IO.File]::WriteAllText($review, $html, [System.Text.Encoding]::UTF8)
Write-Host "Run summary: $summary"
Write-Host "Offline review page: $review"
Write-Host "No asset registry state changed; UE5 and visual approval remain pending."
if ($status -eq "FAILED") { exit 1 }
