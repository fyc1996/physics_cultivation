param(
    [Parameter(Mandatory=$true)][string]$ExecutablePath,
    [Parameter(Mandatory=$true)][string]$ServerPath,
    [Parameter(Mandatory=$true)][string]$ModelPath
)
$ErrorActionPreference = 'Stop'
foreach ($taskPath in @($ExecutablePath,$ServerPath,$ModelPath)) {
    if (-not (Test-Path -LiteralPath $taskPath -PathType Leaf)) { throw "Required file missing: $taskPath" }
}
$taskBuild = Split-Path -Parent $ExecutablePath
$taskSession = Join-Path $taskBuild ('model_sessions\'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $taskSession -Force | Out-Null
# Bind an available loopback port. Health checks also verify that our child remains alive.
$taskListener = New-Object System.Net.Sockets.TcpListener([Net.IPAddress]::Loopback,0)
$taskListener.Start()
$taskPort = $taskListener.LocalEndpoint.Port
$taskListener.Stop()
$taskServer = $null
try {
    $taskArgs = @('-m',('"'+$ModelPath+'"'),'--host','127.0.0.1','--port',"$taskPort",'-ngl','99','-c','4096','-np','1','--no-webui')
    $taskServer = Start-Process -FilePath $ServerPath -ArgumentList $taskArgs -WorkingDirectory (Split-Path -Parent $ServerPath) -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $taskSession 'server.stdout.log') -RedirectStandardError (Join-Path $taskSession 'server.stderr.log')
    Write-Host 'Loading local Qwen3-4B (Vulkan). No download or cloud connection.'
    Write-Host "Model request logs: $taskSession"
    $taskReady = $false
    $taskDeadline = [DateTime]::UtcNow.AddSeconds(60)
    while ([DateTime]::UtcNow -lt $taskDeadline) {
        if ($taskServer.HasExited) { throw "Local model server exited. See $taskSession\server.stderr.log" }
        try {
            $taskHealth = Invoke-RestMethod -Uri "http://127.0.0.1:$taskPort/health" -TimeoutSec 1
            if ($taskHealth.status -eq 'ok') { $taskReady=$true; break }
        } catch { }
        Start-Sleep -Milliseconds 250
    }
    if (-not $taskReady) { throw "Model startup timed out. See $taskSession\server.stderr.log" }
    & $ExecutablePath '--interactive-model' (Join-Path $PSScriptRoot 'choose_npc.ps1') $taskSession "$taskPort"
    if ($LASTEXITCODE -ne 0) { throw "Interactive demo failed: $LASTEXITCODE" }
} finally {
    # Only stop the exact server process started above; leave other local services alone.
    if ($null -ne $taskServer -and -not $taskServer.HasExited) { $taskServer.Kill(); $taskServer.WaitForExit(3000) | Out-Null }
}
