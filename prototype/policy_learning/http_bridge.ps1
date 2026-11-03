param([string]$RequestPath, [string]$ResponsePath, [int]$Port)
$ErrorActionPreference = 'Stop'
$taskUtf8 = New-Object System.Text.UTF8Encoding($false)
$taskBody = [IO.File]::ReadAllBytes($RequestPath)
$taskResponse = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v1/chat/completions" -Method Post -ContentType 'application/json; charset=utf-8' -Body $taskBody -TimeoutSec 30
[IO.File]::WriteAllText($ResponsePath, ($taskResponse | ConvertTo-Json -Depth 40), $taskUtf8)
