param([ValidateSet('All','Test','Generate','Train','Evaluate','Benchmark','Verify','Play')][string]$Mode = 'All', [switch]$Qwen)
$ErrorActionPreference = 'Stop'
$taskPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Run bootstrap.ps1 first' }
function Invoke-PolicyPython([string[]]$taskArgs) {
    & $taskPython @taskArgs
    if ($LASTEXITCODE -ne 0) { throw ('Policy command failed: ' + ($taskArgs -join ' ')) }
}
Push-Location $PSScriptRoot
try {
    if ($Mode -in @('All','Test')) {
        & (Join-Path $PSScriptRoot 'build.ps1')
        Invoke-PolicyPython @('-m','unittest','discover','-s','.','-p','test_*.py')
    }
    if ($Mode -in @('All','Generate')) { Invoke-PolicyPython @('training.py','generate') }
    if ($Mode -in @('All','Train')) { Invoke-PolicyPython @('training.py','train') }
    if ($Mode -in @('All','Evaluate')) { Invoke-PolicyPython @('evaluate.py') }
    if ($Mode -in @('All','Benchmark')) { Invoke-PolicyPython @('benchmark.py') }
    if ($Qwen) { & (Join-Path $PSScriptRoot 'run_qwen.ps1') }
    if ($Mode -in @('All','Verify')) {
        Invoke-PolicyPython @('verify.py')
        if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'artifacts/qwen_comparison.json')) { Invoke-PolicyPython @('report.py') }
    }
    if ($Mode -eq 'Play') { Invoke-PolicyPython @('play.py') }
} finally { Pop-Location }
