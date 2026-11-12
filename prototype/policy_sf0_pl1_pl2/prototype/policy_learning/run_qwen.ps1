param([int]$Port = 18083,
 [string]$ServerPath = 'D:/AI/gpu_inference_validation/tools/llama-server.exe',
 [string]$ModelPath = 'D:/AI/gpu_inference_validation/models/Qwen3-4B-Q4_K_M.gguf')
$ErrorActionPreference = 'Stop'
$taskLogs = Join-Path $PSScriptRoot 'artifacts/qwen_requests'
New-Item -ItemType Directory -Force $taskLogs | Out-Null
$taskServer = $null
try {
    $taskArgs = @('-m',('"'+$ModelPath+'"'),'--host','127.0.0.1','--port',"$Port",'-ngl','99','-c','8192','-np','1','--no-webui')
    $taskServer = Start-Process -FilePath $ServerPath -ArgumentList $taskArgs -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $taskLogs 'server.stdout.log') -RedirectStandardError (Join-Path $taskLogs 'server.stderr.log')
    $taskReady = $false
    for ($taskTry=0; $taskTry -lt 200; $taskTry++) {
        if ($taskServer.HasExited) { throw 'Qwen server exited; inspect server.stderr.log' }
        try {
            $taskHealth = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 1
            if ($taskHealth.status -eq 'ok') { $taskReady=$true; break }
        } catch { }
        Start-Sleep -Milliseconds 250
    }
    if (-not $taskReady) { throw 'Qwen startup timed out' }
    & (Join-Path $PSScriptRoot '.venv/Scripts/python.exe') (Join-Path $PSScriptRoot 'qwen.py') --port $Port
    if ($LASTEXITCODE -ne 0) { throw 'Qwen comparison failed' }
} finally {
    if ($null -ne $taskServer -and -not $taskServer.HasExited) { $taskServer.Kill(); $taskServer.WaitForExit(3000) | Out-Null }
}
