param(
    [string]$Commit
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
$githubHeaders = @{}
$githubCredential = @{}
$ciExitCode = 0
try {
    if (-not $Commit) {
        $Commit = git rev-parse HEAD
        if ($LASTEXITCODE -ne 0) { throw 'Unable to find project commit.' }
    }
    if ($Commit -notmatch '^[a-f0-9]{40}$') { throw 'Expected a full Git commit SHA.' }
    $credentialLines = @('protocol=https', 'host=github.com', 'path=fyc1996/physics_cultivation.git', '')
    $credentialResult = $credentialLines | git credential fill
    if ($LASTEXITCODE -ne 0) { throw 'GitHub authentication is required.' }
    foreach ($credentialLine in $credentialResult) {
        $credentialParts = $credentialLine -split '=', 2
        if ($credentialParts.Count -eq 2) { $githubCredential[$credentialParts[0]] = $credentialParts[1] }
    }
    if (-not $githubCredential.ContainsKey('password')) { throw 'No authenticated GitHub credential available.' }
    $githubHeaders = @{
        Authorization = ('Bearer ' + $githubCredential['password'])
        Accept = 'application/vnd.github+json'
        'User-Agent' = 'Dao-of-AI-CI-Check'
    }
    $runUrl = 'https://api.github.com/repos/fyc1996/physics_cultivation/actions/runs?head_sha=' + $Commit + '&per_page=20'
    $runResponse = Invoke-RestMethod -Uri $runUrl -Headers $githubHeaders
    $projectRuns = @($runResponse.workflow_runs | Where-Object { $_.path -eq '.github/workflows/checks.yml' })
    if ($projectRuns.Count -eq 0) {
        Write-Output 'No Project checks run found for this commit yet.'
        $ciExitCode = 2
    } else {
        $latestRun = $projectRuns | Sort-Object id -Descending | Select-Object -First 1
        $latestRun | Select-Object id, head_sha, status, conclusion, html_url | Format-List
        $jobResponse = Invoke-RestMethod -Uri ($latestRun.jobs_url + '?per_page=100') -Headers $githubHeaders
        $jobResponse.jobs | Select-Object name, status, conclusion | Format-Table -AutoSize
        if ($latestRun.status -ne 'completed') { $ciExitCode = 2 }
        elseif ($latestRun.conclusion -ne 'success') { $ciExitCode = 1 }
    }
} finally {
    $githubHeaders.Clear()
    $githubCredential.Clear()
    $credentialResult = $null
    Pop-Location
}
exit $ciExitCode
