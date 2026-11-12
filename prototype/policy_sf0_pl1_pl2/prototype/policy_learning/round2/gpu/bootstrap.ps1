param(
    [string]$BasePython = 'D:\anaconda3\python.exe',
    [switch]$RunProbe
)
$ErrorActionPreference = 'Stop'
$round2 = Split-Path -Parent $PSScriptRoot
$environmentPath = Join-Path $round2 '.venv-gpu'
$python = Join-Path $environmentPath 'Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    & $BasePython -m venv --without-pip $environmentPath
    if ($LASTEXITCODE -ne 0) { throw 'Creating isolated GPU environment failed' }
}
$lock = Join-Path $PSScriptRoot 'requirements.lock'
$installArguments = @('--disable-pip-version-check', '--no-cache-dir', '--report', (Join-Path $PSScriptRoot 'bootstrap-install-report.json'))
if (Test-Path -LiteralPath $lock) {
    $installArguments += @('--require-hashes', '-r', $lock)
} else {
    $installArguments += @('torch-directml==0.2.5.dev240914', 'numpy==1.26.4')
}
$wheels = Join-Path $PSScriptRoot 'wheels'
if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'wheel-manifest.json')) {
    $installArguments += @('--no-index', '--find-links', $wheels)
}
& $BasePython -m pip --python $python install @installArguments 2>&1 |
    Tee-Object -FilePath (Join-Path $PSScriptRoot 'bootstrap-install.log')
if ($LASTEXITCODE -ne 0) { throw 'Installing isolated GPU dependencies failed' }
& $BasePython -m pip --python $python check
if ($LASTEXITCODE -ne 0) { throw 'Dependency verification failed' }
if ($RunProbe) {
    & $python (Join-Path $PSScriptRoot 'probe.py') 2>&1 |
        Tee-Object -FilePath (Join-Path $PSScriptRoot 'probe.log')
    if ($LASTEXITCODE -ne 0) { throw 'GPU probe failed; inspect probe.json and probe.log' }
}
Write-Output "GPU Python: $python"
