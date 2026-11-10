# Read-only diagnosis of an existing wooden-crate batch. Never starts Blender.
# Windows PowerShell 5.1 / PowerShell 7; writes a diagnostic text file beside
# the old run_summary.json so an art-pipeline failure can be debugged without
# wasting another procedural generation.
[CmdletBinding()]
param([string]$RunDir = "")

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$workspace = Join-Path $repoRoot "art\workspace"
if (-not $RunDir) {
    $latest = Get-ChildItem -LiteralPath $workspace -Directory -Filter "crate_pilot_*" |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latest) { throw "No crate_pilot_* batch under $workspace" }
    $RunDir = $latest.FullName
}
$RunDir = (Resolve-Path -LiteralPath $RunDir).Path
$summaryFile = Join-Path $RunDir "run_summary.json"
if (-not (Test-Path -LiteralPath $summaryFile -PathType Leaf)) {
    throw "No run_summary.json at $RunDir"
}

$entries = @(Get-Content -LiteralPath $summaryFile -Raw -Encoding UTF8 | ConvertFrom-Json)
$lines = New-Object 'System.Collections.Generic.List[string]'
function Record([string]$message) {
    $script:lines.Add($message)
    Write-Host $message
}
function DisplayValue($value) {
    if ($null -eq $value) { return "<MISSING>" }
    if ($value -is [bool]) { return ([string]$value).ToLowerInvariant() }
    return [string]$value
}
function Gate([string]$name, [bool]$passed, $actual, [string]$expectation) {
    $state = if ($passed) { "PASS" } else { "FAIL" }
    Record ("  [{0}] {1}: {2} (expected {3})" -f $state, $name, (DisplayValue $actual), $expectation)
}
function ReadJsonIfExists([string]$path) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        Record "  MISSING: $path"
        return $null
    }
    try {
        return (Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json)
    } catch {
        Record ("  JSON READ ERROR: " + $_.Exception.Message)
        return $null
    }
}
function PrintFile([string]$label, [string]$path) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        Record ("  MISSING {0}: {1}" -f $label, $path)
        return
    }
    $bytes = (Get-Item -LiteralPath $path).Length
    Record ("  {0}: {1} bytes" -f $label, $bytes)
}
Record "Wooden crate batch diagnosis (read-only)"
Record "Run folder: $RunDir"
foreach ($item in $entries) {
    $id = [string]$item.asset_id
    Record ""
    Record ("Asset: {0}, state: {1}" -f $id, (DisplayValue $item.status))
    Record ("Runner error: " + (DisplayValue $item.error))
    Record ("Last stage: " + (DisplayValue $item.last_stage))

    $raw = Join-Path $RunDir ($id + "\raw")
    $out = Join-Path $RunDir ($id + "\processed")
    $generationPath = Join-Path $raw ($id + ".generation.json")
    $reportPath = Join-Path $out ("reports\" + $id + ".json")
    $generation = ReadJsonIfExists $generationPath
    $qa = ReadJsonIfExists $reportPath
    $expected = @($item.target_dimensions_cm)
    if ($generation) {
        Record "Generator measurements:"
        Gate "generator ID" ($generation.asset_id -eq $id) $generation.asset_id $id
        Gate "generator topology edges" ($null -ne $generation.metrics.non_manifold_edges -and
             $generation.metrics.non_manifold_edges -eq 0) $generation.metrics.non_manifold_edges "0"
        Gate "generator UV layers" ($null -ne $generation.metrics.uv_layers -and
             $generation.metrics.uv_layers -ge 1) $generation.metrics.uv_layers ">= 1"
        Record ("  parts: " + (DisplayValue $generation.metrics.parts))
    }
    if ($qa) {
        Record "Processed quality gates (the previously combined failure is expanded):"
        Gate "asset ID" ($qa.asset_id -eq $id) $qa.asset_id $id
        Gate "non-manifold edges" ($null -ne $qa.metrics.non_manifold_edges -and
             $qa.metrics.non_manifold_edges -eq 0) $qa.metrics.non_manifold_edges "0"
        Gate "collision_generated" ($qa.metrics.collision_generated -eq $true) $qa.metrics.collision_generated "true"
        Gate "uv_layers" ($null -ne $qa.metrics.uv_layers -and
             $qa.metrics.uv_layers -ge 1) $qa.metrics.uv_layers ">= 1"
        Gate "materials" ($null -ne $qa.metrics.materials -and
             $qa.metrics.materials -ge 1) $qa.metrics.materials ">= 1"
        Record ("  processor status: " + (DisplayValue $qa.quality_status))
        if ($qa.pbr) {
            Record ("  PBR generator: " + (DisplayValue $qa.pbr.generator))
            Record ("  PBR preset: " + (DisplayValue $qa.pbr.surface_preset))
        }
        Record ("  mesh vertex count: " + (DisplayValue $qa.metrics.vertices))
        Record ("  mesh face count: " + (DisplayValue $qa.metrics.faces))
        if ($qa.warnings) {
            foreach ($warning in @($qa.warnings)) { Record ("  warning: " + $warning) }
        }
    }
    if ($expected.Count -eq 3) {
        for ($axis = 0; $axis -lt 3; $axis++) {
            $want = [double]$expected[$axis]
            if ($generation) {
                $got = [double]$generation.metrics.dimensions_cm[$axis]
                Gate ("generated dimension axis " + $axis) ([Math]::Abs($got - $want) -le 0.1) $got ("{0} cm +/- 0.1" -f $want)
            }
            if ($qa) {
                $got = [double]$qa.metrics.dimensions_cm[$axis]
                Gate ("processed dimension axis " + $axis) ([Math]::Abs($got - $want) -le ($want * 0.07)) $got ("{0} cm +/- 7%" -f $want)
            }
        }
    }
    Record "Local output files (no regeneration):"
    PrintFile "OBJ" (Join-Path $raw ($id + ".obj"))
    PrintFile "preview" (Join-Path $out ("previews\" + $id + ".png"))
    PrintFile "FBX" (Join-Path $out ("SM_" + $id + ".fbx"))
    PrintFile "BLEND" (Join-Path $out ("SM_" + $id + ".blend"))
    foreach ($map in @("BaseColor", "Roughness", "Normal_OpenGL")) {
        PrintFile $map (Join-Path $out ("textures\T_" + $id + "_" + $map + ".png"))
    }
    foreach ($phase in @("generation", "processing")) {
        $stageFile = Join-Path (Join-Path $RunDir $id) ($phase + ".stage.log")
        $logFile = Join-Path (Join-Path $RunDir $id) ($phase + ".log")
        if (Test-Path -LiteralPath $stageFile -PathType Leaf) {
            Record ("  {0} last stage: {1}" -f $phase, (Get-Content -LiteralPath $stageFile -Tail 1))
        }
        if (Test-Path -LiteralPath $logFile -PathType Leaf) {
            $errors = @(Get-Content -LiteralPath $logFile |
                Select-String -Pattern 'FAILED', 'Traceback', 'Error:', 'Exception' |
                Select-Object -Last 3 | ForEach-Object { $_.Line })
            foreach ($line in $errors) { Record ("  {0} log: {1}" -f $phase, $line) }
        }
    }
}
$diagnosis = Join-Path $RunDir "diagnostic_summary.txt"
[System.IO.File]::WriteAllLines($diagnosis, $lines, [System.Text.Encoding]::UTF8)
Write-Host ("Diagnostic saved: " + $diagnosis)
Write-Host "No Blender process launched, no original asset files overwritten."
