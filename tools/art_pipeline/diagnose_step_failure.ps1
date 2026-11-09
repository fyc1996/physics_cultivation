# Inspect an existing step pilot run. No Blender process is launched.
[CmdletBinding()]
param([string]$RunDir = "")

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $RunDir) {
    $workspace = Join-Path $repoRoot "art\workspace"
    $runs = @(Get-ChildItem -LiteralPath $workspace -Directory -Filter "step_pilot_*" |
        Sort-Object LastWriteTime -Descending)
    if ($runs.Count -eq 0) { throw "No local step_pilot run directories found." }
    $RunDir = $runs[0].FullName
}
$runPath = (Resolve-Path -LiteralPath $RunDir).Path
$summaryPath = Join-Path $runPath "run_summary.json"
if (-not (Test-Path -LiteralPath $summaryPath -PathType Leaf)) {
    throw "run_summary.json missing: $summaryPath"
}
$rows = @(Get-Content -LiteralPath $summaryPath -Encoding UTF8 -Raw | ConvertFrom-Json)
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("Stone step diagnostic summary")
$lines.Add("Run directory: $runPath")
$lines.Add("Assets: $($rows.Count)")
foreach ($asset in $rows) {
    $assetId = [string]$asset.asset_id
    $assetDir = Join-Path $runPath $assetId
    $lines.Add("")
    $lines.Add("===== $assetId =====")
    $lines.Add("Status: $($asset.status)")
    if ($asset.PSObject.Properties["error"]) {
        $lines.Add("Runner error: $($asset.error)")
    }
    if ($asset.PSObject.Properties["last_stage"]) {
        $lines.Add("Last stage (runner): $($asset.last_stage)")
    }

    $generationReport = Join-Path $assetDir ("raw\" + $assetId + ".generation.json")
    $processingReport = Join-Path $assetDir ("processed\reports\" + $assetId + ".json")
    $lines.Add("Geometry report: $(Test-Path -LiteralPath $generationReport -PathType Leaf)")
    $lines.Add("Processing report: $(Test-Path -LiteralPath $processingReport -PathType Leaf)")
    foreach ($phase in @("generation", "processing")) {
        $phaseLog = Join-Path $assetDir ($phase + ".log")
        $stageLog = Join-Path $assetDir ($phase + ".stage.log")
        if (Test-Path -LiteralPath $stageLog -PathType Leaf) {
            $checkpoint = @(Get-Content -LiteralPath $stageLog -Tail 1)
            if ($checkpoint.Count -gt 0) {
                $lines.Add(("{0} checkpoint: {1}" -f $phase, $checkpoint[-1]))
            }
        }
        if (-not (Test-Path -LiteralPath $phaseLog -PathType Leaf)) {
            $lines.Add("$phase log: not found (stage may not have started)")
            continue
        }
        $lines.Add("$phase log: $phaseLog")
        $tail = @(Get-Content -LiteralPath $phaseLog -Tail 12)
        foreach ($entry in $tail) {
            $snippet = [string]$entry
            if ($snippet.Length -gt 250) {
                $snippet = $snippet.Substring(0, 250) + " ...[truncated]"
            }
            $lines.Add("  " + $snippet)
        }
    }
    $crashCopy = Join-Path $assetDir "blender.crash.txt"
    if (Test-Path -LiteralPath $crashCopy -PathType Leaf) {
        $lines.Add("Captured Blender native crash: $crashCopy")
        $nativeTail = @(Get-Content -LiteralPath $crashCopy -Tail 12)
        foreach ($entry in $nativeTail) {
            $snippet = [string]$entry
            if ($snippet.Length -gt 250) {
                $snippet = $snippet.Substring(0, 250) + " ...[truncated]"
            }
            $lines.Add("  " + $snippet)
        }
    }
}
$outFile = Join-Path $runPath "diagnostic_summary.txt"
[System.IO.File]::WriteAllLines($outFile, [string[]]$lines, [System.Text.Encoding]::UTF8)
foreach ($line in $lines) { Write-Host $line }
Write-Host ("Report saved: " + $outFile)
Write-Host "No Blender jobs were started."
