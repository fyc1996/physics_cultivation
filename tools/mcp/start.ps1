$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
function Test-LocalPort([int]$Port) {
    $client = [System.Net.Sockets.TcpClient]::new()
    try { $client.Connect('127.0.0.1', $Port); return $true }
    catch { return $false }
    finally { $client.Dispose() }
}
if (-not (Test-LocalPort 9876)) {
    $bootstrap = Join-Path $PSScriptRoot 'start_blender.py'
    Start-Process -FilePath 'D:/Blender Foundation/Blender 5.2/blender.exe' -ArgumentList @('--python', ('"' + $bootstrap + '"')) -WindowStyle Hidden
}
if (-not (Test-LocalPort 8000)) {
    $ueProject = Join-Path $projectRoot 'ue5/我的项目/我的项目.uproject'
    Start-Process -FilePath 'D:/UE_5.8/Engine/Binaries/Win64/UnrealEditor.exe' -ArgumentList @(('"' + $ueProject + '"'), '-ModelContextProtocolStartServer', '-ModelContextProtocolPort=8000') -WindowStyle Hidden
}
