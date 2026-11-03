param(
    [ValidateSet('rule','model')][string]$Mode = 'rule',
    [int]$Count = 500, [int]$Seed = 7, [int]$Scarcity = 1, [int]$Rounds = 24,
    [int]$PreferenceShift = 0, [int]$MessageDelay = 0, [int]$CacheRamMiB = 0,
    [string]$Output, [switch]$SkipPreferenceProbes,
    [string]$ServerPath = 'D:\AI\gpu_inference_validation\tools\llama-server.exe',
    [string]$ModelPath = 'D:\AI\gpu_inference_validation\models\Qwen3-4B-Q4_K_M.gguf'
)
$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
if (-not $Output) { $Output = Join-Path $taskRoot ('runs\' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff') + '_' + $Mode) }
$taskArgs = @('-X','utf8',(Join-Path $taskRoot 'run.py'),'--mode',$Mode,'--count',$Count,'--seed',$Seed,'--scarcity',$Scarcity,'--rounds',$Rounds,'--preference-shift',$PreferenceShift,'--message-delay',$MessageDelay,'--cache-ram-mib',$CacheRamMiB,'--output',$Output)
$taskProcess = $null
try {
    if ($Mode -eq 'model') {
        $taskStartup = [System.Diagnostics.Stopwatch]::StartNew()
        $taskLogs = Join-Path $taskRoot 'build'
        $taskLogId = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
        $taskProcess = Start-Process -FilePath $ServerPath -ArgumentList @('-m',('"' + $ModelPath + '"'),'-ngl','99','--host','127.0.0.1','--port','8187','--parallel','4','--ctx-size','16384','--threads','6','--cache-ram',$CacheRamMiB,'--no-webui') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $taskLogs ($taskLogId + '.server.out.log')) -RedirectStandardError (Join-Path $taskLogs ($taskLogId + '.server.err.log'))
        $taskReady = $false
        for ($taskAttempt=0; $taskAttempt -lt 90; $taskAttempt++) {
            if ($taskProcess.HasExited) { throw 'Owned model server exited; inspect build logs.' }
            try { $taskHealth = Invoke-RestMethod 'http://127.0.0.1:8187/health' -TimeoutSec 1; if ($taskHealth.status -eq 'ok') { $taskReady=$true;break } } catch { }
            Start-Sleep -Milliseconds 1000
        }
        if (-not $taskReady) { throw 'Model startup timeout.' }
        $taskArgs += @('--model-pid',$taskProcess.Id,'--model-startup-seconds',$taskStartup.Elapsed.TotalSeconds.ToString([System.Globalization.CultureInfo]::InvariantCulture))
    }
    & python @taskArgs
    if ($LASTEXITCODE -ne 0) { throw 'Shared validation failed.' }
    if ($Mode -eq 'model' -and -not $SkipPreferenceProbes) {
        & python -X utf8 (Join-Path $taskRoot 'probe_preferences.py') --output (Join-Path $Output 'preference_probes.json')
        if ($LASTEXITCODE -ne 0) { throw 'Preference diagnostic failed.' }
    }
} finally {
    if ($taskProcess -and -not $taskProcess.HasExited) { Stop-Process -Id $taskProcess.Id }
}
