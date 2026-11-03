# First-time dependency acquisition only; subsequent training/inference is offline.
param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$taskPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    & $Python -m venv --without-pip (Join-Path $PSScriptRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
}
& $Python -m pip --python $taskPython install --extra-index-url https://download.pytorch.org/whl/cpu -r (Join-Path $PSScriptRoot 'requirements.lock')
if ($LASTEXITCODE -ne 0) { throw 'Isolated dependency installation failed' }
$taskVendor = Join-Path $PSScriptRoot 'vendor/ort'
New-Item -ItemType Directory -Force $taskVendor | Out-Null
$taskHeaders = @('onnxruntime_cxx_api.h','onnxruntime_cxx_inline.h','onnxruntime_c_api.h','onnxruntime_float16.h')
foreach ($taskHeader in $taskHeaders) {
    Invoke-WebRequest -UseBasicParsing -Uri ('https://raw.githubusercontent.com/microsoft/onnxruntime/v1.20.1/include/onnxruntime/core/session/' + $taskHeader) -OutFile (Join-Path $taskVendor $taskHeader)
}
& $Python -m pip --python $taskPython check
if ($LASTEXITCODE -ne 0) { throw 'Dependency consistency check failed' }
