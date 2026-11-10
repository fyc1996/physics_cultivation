# Windows PowerShell 5.1/7; ASCII-only. One run for all 31 remaining P0 assets.
# A reusable Python batch maintains one grouped offline review and resumes
# previously successful assets without regenerating approved prototypes.
[CmdletBinding()]
param(
    [string]$BlenderPath = "D:\Blender Foundation\Blender 5.2\blender.exe",
    [switch]$RunTests,
    [switch]$DryRun,
    [switch]$NoOpenReview
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$runner = Join-Path $PSScriptRoot "run_p0_batch.py"
if (-not (Test-Path -LiteralPath $runner -PathType Leaf)) {
    throw "Missing P0 batch orchestrator: $runner"
}
$python = Get-Command "python.exe" -ErrorAction SilentlyContinue
if (-not $python) {
    throw "Python is required to run the existing art-pipeline contract tests and batch."
}
if (-not $DryRun -and -not (Test-Path -LiteralPath $BlenderPath -PathType Leaf)) {
    throw "Blender 5.2.3 executable not found: $BlenderPath"
}
$argsList = @($runner, "--blender", $BlenderPath)
if ($RunTests) { $argsList += "--run-tests" }
if ($DryRun) { $argsList += "--dry-run" }
Push-Location $repoRoot
try {
    & $python.Source @argsList
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}
$review = Join-Path $repoRoot "art\workspace\p0_remaining_batch_v1\review.html"
# Do not open a stale first-batch HTML if tests abort before any
# regeneration. A completed successful V2 run always writes a fresh index.
if ($exitCode -eq 0 -and -not $DryRun -and -not $NoOpenReview -and
    (Test-Path -LiteralPath $review -PathType Leaf)) {
    Start-Process -FilePath $review
}
Write-Host "Batch review: $review"
if ($exitCode -ne 0) {
    throw "P0 batch was incomplete or a QA/test gate failed (exit code $exitCode). Review page contains per-asset diagnostics; rerun after a targeted fix and successful items will be reused."
}
Write-Host "P0 remaining assets generated with QA gates; visual and UE5 review remain pending."
