param([ValidateSet('All','Test','Generate','Train','GPU','Evaluate','Benchmark','Verify','Play')][string]$Mode='All',
      [ValidateSet('cpu','gpu')][string]$Model='cpu', [string]$Case='safe_income')
$ErrorActionPreference='Stop'
$taskCpu=Join-Path $PSScriptRoot '../.venv/Scripts/python.exe'
$taskGpu=Join-Path $PSScriptRoot '.venv-gpu/Scripts/python.exe'
function Invoke-PL2Cpu([string[]]$taskArguments) {
    & $taskCpu @taskArguments
    if ($LASTEXITCODE -ne 0) { throw ('CPU stage failed: '+($taskArguments -join ' ')) }
}
function Invoke-PL2Gpu([string[]]$taskArguments) {
    if (-not (Test-Path -LiteralPath $taskGpu)) { throw 'Run round2/gpu/bootstrap.ps1 first' }
    & $taskGpu @taskArguments
    if ($LASTEXITCODE -ne 0) { throw ('GPU stage failed: '+($taskArguments -join ' ')) }
}
Push-Location $PSScriptRoot
try {
    if ($Mode -in @('All','Test')) {
        & (Join-Path $PSScriptRoot 'build.ps1')
        Invoke-PL2Cpu @('-m','unittest','discover','-s','.','-p','test_*.py')
        if (Test-Path -LiteralPath $taskGpu) { Invoke-PL2Gpu @('-m','unittest','discover','-s','gpu','-p','test_optimizer.py') }
    }
    if ($Mode -in @('All','Generate')) { Invoke-PL2Cpu @('learning.py','generate') }
    if ($Mode -in @('All','Train')) { Invoke-PL2Cpu @('learning.py','train') }
    if ($Mode -in @('All','GPU')) {
        Invoke-PL2Gpu @('gpu/probe.py')
        Invoke-PL2Gpu @('gpu/train_selected.py')
        Invoke-PL2Cpu @('gpu_export.py')
    }
    if ($Mode -in @('All','Evaluate')) { Invoke-PL2Cpu @('assessment.py','evaluate') }
    if ($Mode -in @('All','Benchmark')) { Invoke-PL2Cpu @('assessment.py','benchmark') }
    if ($Mode -in @('All','Verify')) {
        Invoke-PL2Cpu @('verify.py')
        Invoke-PL2Cpu @('report.py')
    }
    if ($Mode -eq 'Play') { Invoke-PL2Cpu @('play.py','--model',$Model,'--case',$Case) }
} finally { Pop-Location }
