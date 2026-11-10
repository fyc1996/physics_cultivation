# Windows PowerShell 5.1 / PowerShell 7; ASCII-only script source.
# Read-only Blender evidence; creates a missing offline HTML page only.
# Never starts Blender, rewrites model/texture/QA data or mutates the registry.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [string]$RunDir
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-NonEmptyFile {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Missing asset evidence: $Path"
    }
    if ((Get-Item -LiteralPath $Path).Length -le 0) {
        throw "Empty asset evidence: $Path"
    }
}
function Read-Json {
    param([string]$Path)
    Assert-NonEmptyFile $Path
    return Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
}

$runDir = (Resolve-Path -LiteralPath $RunDir).Path
$assetId = "ENV_SHELF_MARKET_A001"
$summaryPath = Join-Path $runDir "run_summary.json"
$records = @(Read-Json $summaryPath)
if ($records.Count -ne 1) { throw "Expected one shelf run result in run_summary.json" }
$record = $records[0]
if ($record.asset_id -ne $assetId -or
    $record.shelf_type -ne "market_display" -or
    $record.status -ne "READY_FOR_REVIEW" -or
    $record.automatic_qa -notin @("REVIEW_REQUIRED", "PASS") -or
    [string]$record.error -ne "") {
    throw "This shelf batch has not passed the automated runner QA gates"
}

$assetDir = Join-Path $runDir $assetId
$rawDir = Join-Path $assetDir "raw"
$processedDir = Join-Path $assetDir "processed"
$rawObj = Join-Path $rawDir ($assetId + ".obj")
$generationPath = Join-Path $rawDir ($assetId + ".generation.json")
$qaPath = Join-Path $processedDir ("reports\" + $assetId + ".json")
$preview = Join-Path $processedDir ("previews\" + $assetId + ".png")
$previewBack = Join-Path $processedDir ("previews\" + $assetId + "_Back.png")
$fbx = Join-Path $processedDir ("SM_" + $assetId + ".fbx")
$blend = Join-Path $processedDir ("SM_" + $assetId + ".blend")
$textureDir = Join-Path $processedDir "textures"
$textureNames = @(
    ("T_" + $assetId + "_BaseColor.png")
    ("T_" + $assetId + "_Roughness.png")
    ("T_" + $assetId + "_Normal_OpenGL.png")
)
# Use an explicitly constructed list: Powershell array literals do not
# guarantee that a concatenation expression inside @() flattens as expected.
$requiredFiles = @($rawObj, $generationPath, $qaPath, $preview,
                   $previewBack, $fbx, $blend)
foreach ($name in $textureNames) {
    $requiredFiles += (Join-Path $textureDir $name)
}
foreach ($file in $requiredFiles) { Assert-NonEmptyFile $file }

$generation = Read-Json $generationPath
$qa = Read-Json $qaPath
if ($generation.asset_id -ne $assetId -or
    $generation.shelf_type -ne "market_display" -or
    $generation.generator -ne "blender_procedural_wood_shelf_v1" -or
    [int]$generation.seed -ne [int]$record.seed -or
    $generation.metrics.parts -ne 33 -or
    $generation.metrics.uprights -ne 4 -or
    $generation.metrics.shelf_support_rails -ne 12 -or
    $generation.metrics.shelf_boards -ne 9 -or
    $generation.metrics.top_frame_rails -ne 4 -or
    $generation.metrics.braces -ne 4 -or
    $generation.metrics.non_manifold_edges -ne 0 -or
    $generation.metrics.uv_layers -lt 1) {
    throw "Shelf generator report failed provenance or topology checks"
}
if ($qa.asset_id -ne $assetId -or
    $qa.quality_status -notin @("REVIEW_REQUIRED", "PASS") -or
    $qa.metrics.non_manifold_edges -ne 0 -or
    $qa.metrics.collision_generated -ne $true -or
    $qa.metrics.uv_layers -lt 1 -or
    $qa.metrics.materials -lt 1 -or
    $qa.metrics.mesh_cleanup.merge_by_distance_applied -ne $false -or
    $qa.metrics.mesh_cleanup.non_manifold_after_cleanup -ne 0 -or
    $qa.pbr.generator -ne "procedural_wood_uv_atlas_v2" -or
    $qa.pbr.surface_preset -ne "wood_prop" -or
    $qa.pbr.variation_tiles -ne 4 -or
    $qa.pbr.visual_preset -ne "matte_aged_wood_review_v2") {
    throw "Shelf processor QA did not pass required material, geometry or collision checks"
}
foreach ($map in @("base_color", "roughness", "normal_opengl")) {
    if (-not $qa.pbr.files.PSObject.Properties[$map]) {
        throw "Missing wood PBR report entry: $map"
    }
}
$target = @([double]120, [double]45, [double]165)
for ($axis = 0; $axis -lt 3; $axis++) {
    if ([Math]::Abs([double]$generation.metrics.dimensions_cm[$axis] - $target[$axis]) -gt 0.1) {
        throw "Generator dimensions mismatch on axis $axis"
    }
    if ([Math]::Abs([double]$qa.metrics.dimensions_cm[$axis] - $target[$axis]) -gt ($target[$axis] * 0.07)) {
        throw "Processor dimensions mismatch on axis $axis"
    }
}
$reviewPath = Join-Path $runDir "review.html"
if (Test-Path -LiteralPath $reviewPath) {
    throw "A review page already exists, refusing to overwrite it: $reviewPath"
}

# All text in this script is ASCII so Windows PowerShell 5.1's ANSI fallback
# cannot corrupt Chinese punctuation into part of a PowerShell variable.
# Browser-side HTML numeric entities retain Chinese copy in offline mode.
$dimensionText = "{0} x {1} x {2} cm" -f $target[0], $target[1], $target[2]
$automaticQa = [string]$record.automatic_qa
$html = @"
<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Market wooden shelf prototype review</title>
<style>body{font-family:system-ui,sans-serif;background:#202524;color:#e9ede9;margin:24px;max-width:900px}
h1{font-size:24px}article{background:#303735;padding:18px;border-radius:12px}
.views{display:grid;grid-template-columns:1fr;gap:16px}
img{width:100%;max-width:650px;display:block;border-radius:8px}
a{color:#afd7c0}small{color:#c4cbc6}</style></head>
<body><h1>&#22346;&#24066;&#36135;&#26550; A001 &middot; &#31163;&#32447;&#21407;&#22411;&#23457;&#26680;</h1>
<p>&#19977;&#23618;&#24320;&#25918;&#24335;&#26408;&#21046;&#38472;&#21015;&#26550; ($($dimensionText)).
&#35831;&#26816;&#26597;&#19977;&#23618;&#25215;&#26495;&#12289;&#27491;&#38754;&#21462;&#25918;&#31354;&#38388;&#12289;&#32972;&#38754; X &#25745;&#12289;&#20391;&#38754;&#26012;&#25745;&#21644;&#26408;&#32441;&#26041;&#21521;&#12290;</p>
<article><h2>$assetId &middot; 3-tier market display shelf</h2>
<div class="views">
<img src="$assetId/processed/previews/$assetId.png" alt="Front three-quarter view of market shelf">
<img src="$assetId/processed/previews/$($assetId)_Back.png" alt="Rear three-quarter view of X braces">
</div>
<p>Automatic QA: $automaticQa; status: READY_FOR_REVIEW. Not HUMAN_APPROVED or UE5 verified.</p>
<p><a href="$assetId/processed/reports/$assetId.json">QA report</a> &middot;
<a href="$assetId/raw/$assetId.generation.json">Generation report</a></p>
<p><a href="$assetId/processed/textures/T_$($assetId)_BaseColor.png">Wood BaseColor</a> &middot;
<a href="$assetId/processed/textures/T_$($assetId)_Roughness.png">Roughness</a> &middot;
<a href="$assetId/processed/textures/T_$($assetId)_Normal_OpenGL.png">Normal OpenGL</a></p>
</article>
<p><small>Rebuilt from validated existing files only; no Blender invocation.
Not HUMAN_APPROVED, UE_IMPORTED or IN_GAME_VERIFIED.</small></p></body></html>
"@
[System.IO.File]::WriteAllText($reviewPath, $html, [System.Text.Encoding]::UTF8)
Write-Host "Existing shelf QA and exports reused; no Blender run was started."
Write-Host "Offline review page: $reviewPath"
