# Windows PowerShell 5.1 / PowerShell 7. One P0 wooden market stall per run.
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
                'WOOD_STALL_GENERATION_FAILED', 'ASSET_PROCESSING_FAILED' |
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

$runName = "stall_pilot_{0}_{1}" -f (Get-Date -Format "yyyyMMdd_HHmmss"), ([guid]::NewGuid().ToString("N").Substring(0, 6))
$runDir = Join-Path $repoRoot ("art\workspace\" + $runName)
New-Item -ItemType Directory -Path $runDir -Force | Out-Null
Write-Host "Wood stall pilot output: $runDir"

if ($RunTests) {
    $python = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if (-not $python) { throw "Python not found; install it or omit -RunTests." }
    Invoke-LoggedCommand -Executable $python.Source -Arguments @(
        "-m", "unittest", "discover", "-s",
        (Join-Path $repoRoot "tools\art_pipeline\tests"), "-v"
    ) -Log (Join-Path $runDir "registry-tests.log")
    Write-Host "Registry, crate and wood-stall contract tests passed."
}

$configFile = Join-Path $PSScriptRoot "config\wood_stall_profiles.json"
$generator = Join-Path $PSScriptRoot "blender\generate_wood_stall.py"
$processor = Join-Path $PSScriptRoot "blender\process_static_asset.py"
$woodMaterial = Join-Path $PSScriptRoot "blender\wood_pbr.py"
foreach ($required in @($configFile, $generator, $processor, $woodMaterial)) { Assert-NonEmptyFile $required }
$config = Get-Content -LiteralPath $configFile -Raw -Encoding UTF8 | ConvertFrom-Json
if ($config.schema_version -ne 1 -or -not $config.profiles.PSObject.Properties["wooden_counter"]) {
    throw "Wood stall wooden_counter profile missing"
}
$p = $config.profiles.wooden_counter
if (-not $p.enabled_for_pilot) { throw "Wood stall pilot profile is disabled" }
$assetId = [string]$p.asset_id
if ($assetId -ne "ENV_STALL_MARKET_A001") { throw "Unexpected wood stall asset ID: $assetId" }
$targetDims = @($p.target_dimensions_cm)
if ($targetDims.Count -ne 3) { throw "Wood stall target dimensions missing" }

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
    Write-Host "Generating $assetId three-tier market stall (seed $Seed)..."
    Invoke-LoggedCommand -Executable $blenderExe -Arguments @(
        "--background", "--factory-startup", "--python-exit-code", "3",
        "--python", $generator,
        "--", "--output", $rawObj,
        "--asset-id", $assetId, "--stall-type", "wooden_counter",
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
    if ($generation.generator -ne "blender_procedural_wood_stall_v1" -or
        $generation.stall_type -ne "wooden_counter" -or
        $generation.asset_id -ne $assetId -or [int]$generation.seed -ne $Seed) {
        throw "Wood stall generator report metadata invalid"
    }
    if ($generation.metrics.non_manifold_edges -ne 0 -or $generation.metrics.uv_layers -lt 1) {
        throw "Generated wood stall has open topology or no longitudinal UV"
    }
    $expectedCounterBoards = [int]$p.counter_board_count
    $expectedStorageBoards = [int]$p.lower_board_count
    $expectedRoofBoards = [int]$p.roof_board_count
    $expectedParts = 4 + 8 + $expectedCounterBoards + $expectedStorageBoards + 1 + 2 + 2 + $expectedRoofBoards + 2
    if ($generation.metrics.parts -ne $expectedParts -or
        $generation.metrics.uprights -ne 4 -or
        $generation.metrics.deck_support_rails -ne 8 -or
        $generation.metrics.counter_boards -ne $expectedCounterBoards -or
        $generation.metrics.lower_storage_boards -ne $expectedStorageBoards -or
        $generation.metrics.fascia -ne 1 -or
        $generation.metrics.roof_headers -ne 2 -or
        $generation.metrics.roof_side_rafters -ne 2 -or
        $generation.metrics.roof_boards -ne $expectedRoofBoards -or
        $generation.metrics.canopy_edge_boards -ne 2) {
        throw "Wood stall assembly count mismatch: expected $expectedParts independent timbers"
    }
    if ([Math]::Abs([double]$generation.metrics.roof_drop_cm - [double]$p.roof_drop_cm) -gt 0.01) {
        throw "Stall canopy slope does not match the configured roof drop"
    }
    if ([Math]::Abs([double]$generation.metrics.roof_upper_z_cm - [double]$targetDims[2]) -gt 0.1) {
        throw "Stall canopy roof peak lies outside the configured height"
    }
    if ([Math]::Abs([double]$generation.metrics.roof_y_extent_cm - ([double]$targetDims[1] / 2)) -gt 0.1) {
        throw "Stall canopy does not match the configured outer roof depth"
    }
    if ([Math]::Abs([double]$generation.metrics.eave_overhang_x_cm -
                    [double]$p.eave_overhang_x_cm) -gt 0.01 -or
        [Math]::Abs([double]$generation.metrics.eave_overhang_y_cm -
                    [double]$p.eave_overhang_y_cm) -gt 0.01 -or
        [Math]::Abs([double]$generation.metrics.counter_fascia_height_cm -
                    [double]$p.fascia_height_cm) -gt 0.01) {
        throw "Stall A001 front apron/eave provenance mismatch"
    }
    for ($axis = 0; $axis -lt 3; $axis++) {
        $expected = [double]$targetDims[$axis]
        $generated = [double]$generation.metrics.dimensions_cm[$axis]
        if ([Math]::Abs($generated - $expected) -gt 0.1) {
            throw "Generated stall dimension mismatch axis $axis : $generated vs $expected cm"
        }
    }

    $qa = Get-Content -LiteralPath $qaFile -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($qa.asset_id -ne $assetId) { throw "Stall QA asset_id mismatch: expected $assetId, got $($qa.asset_id)" }
    if ($null -eq $qa.metrics.non_manifold_edges -or $qa.metrics.non_manifold_edges -ne 0) {
        throw "Stall QA non_manifold_edges must be 0; got $($qa.metrics.non_manifold_edges)"
    }
    if ($qa.metrics.collision_generated -ne $true) { throw "Stall QA collision_generated must be true" }
    if ($null -eq $qa.metrics.uv_layers -or $qa.metrics.uv_layers -lt 1) { throw "Stall QA uv_layers must be >= 1" }
    if ($null -eq $qa.metrics.materials -or $qa.metrics.materials -lt 1) { throw "Stall QA materials must be >= 1" }
    for ($axis = 0; $axis -lt 3; $axis++) {
        $expected = [double]$targetDims[$axis]
        $processed = [double]$qa.metrics.dimensions_cm[$axis]
        if ([Math]::Abs($processed - $expected) -gt ($expected * 0.07)) {
            throw "Processed stall dimension drift exceeds 7 percent on axis $axis : $processed vs $expected cm"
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
        throw "Wood stall cleanup unexpectedly welded independent timber shells"
    }
    if ($qa.metrics.mesh_cleanup.non_manifold_after_cleanup -ne 0) {
        throw "Wood stall cleanup still has non-manifold edges"
    }
    if ($qa.quality_status -notin @("REVIEW_REQUIRED", "PASS")) {
        throw "Unexpected stall processor quality status: $($qa.quality_status)"
    }
    $automaticQa = [string]$qa.quality_status
    $status = "READY_FOR_REVIEW"
    Write-Host "Wood stall generated; automated QA gates passed. Preview: $preview"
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
    Write-Warning ("Wood stall FAILED: " + $errorMessage)
    Write-Warning ("Last stage: " + $lastStage)
}

$result = [pscustomobject]@{
    asset_id = $assetId
    stall_type = "wooden_counter"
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

# Offline HTML: ASCII-only script for PowerShell 5.1 ANSI fallback.
$review = Join-Path $runDir "review.html"
$dimensionText = "{0} x {1} x {2} cm" -f $targetDims[0], $targetDims[1], $targetDims[2]
if ($status -eq "READY_FOR_REVIEW") {
    $card = @"
<article><h2>$assetId &middot; wooden serving counter stall</h2>
<div class="views">
<img src="$assetId/processed/previews/$assetId.png" alt="Front view of wooden serving counter and sloped canopy">
<img src="$assetId/processed/previews/$($assetId)_Back.png" alt="Rear view of wooden market stall and storage">
</div>
<p>Automatic QA: $automaticQa. Await human visual prototype review, not UE5 acceptance.</p>
<p><a href="$assetId/processed/reports/$assetId.json">QA report</a> &middot;
<a href="$assetId/raw/$assetId.generation.json">Generator report</a></p>
<p><a href="$assetId/processed/textures/T_$($assetId)_BaseColor.png">Wood BaseColor</a> &middot;
<a href="$assetId/processed/textures/T_$($assetId)_Roughness.png">Roughness</a> &middot;
<a href="$assetId/processed/textures/T_$($assetId)_Normal_OpenGL.png">Normal OpenGL</a></p>
</article>
"@
} else {
    $card = "<article><h2>$assetId &middot; wooden serving counter stall</h2><p>FAILED. Inspect generation.log, processing.log and run_summary.json.</p></article>"
}
$html = @"
<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Market wooden stall A001 prototype review</title>
<style>body{font-family:system-ui,sans-serif;background:#202524;color:#e9ede9;margin:24px;max-width:900px}
h1{font-size:24px}article{background:#303735;padding:18px;border-radius:12px}
img{width:100%;max-width:650px;display:block;border-radius:8px}.views{display:grid;grid-template-columns:1fr;gap:16px}
a{color:#afd7c0}small{color:#c4cbc6}</style></head>
<body><h1>&#22346;&#24066;&#26408;&#25674;&#20301; A001 &#183; &#31163;&#32447;&#21407;&#22411;&#23457;&#26680;</h1>
<p>&#26408;&#21046;&#26588;&#21488;&#19982;&#26012;&#22369;&#26408;&#26495;&#26842;&#39030; ($($dimensionText)).
&#26816;&#26597;&#27491;&#38754;&#20132;&#26131;&#26588;&#21488;&#12289;&#19979;&#26041;&#20648;&#29289;&#38548;&#23618;&#12289;&#21069;&#21518;&#26842;&#39030;&#39640;&#24230;&#12289;&#36974;&#38632;&#32467;&#26500;&#21644;&#26408;&#32441;&#12290;</p>
$card
<p><small>Local Blender preview only. Not HUMAN_APPROVED, UE_IMPORTED or
IN_GAME_VERIFIED. Local asset registry state has not changed.</small></p>
</body></html>
"@
[System.IO.File]::WriteAllText($review, $html, [System.Text.Encoding]::UTF8)
Write-Host "Run summary: $summary"
Write-Host "Offline review page: $review"
Write-Host "No asset registry state changed; UE5 and visual approval remain pending."
if ($status -eq "FAILED") { exit 1 }
