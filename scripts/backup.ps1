param()

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try {
    $changes = @(git status --porcelain)
    if ($LASTEXITCODE -ne 0) { throw 'This folder is not a valid Git repository.' }
    if ($changes.Count -gt 0) {
        throw 'Commit project changes before backup. Ignored saves and secrets are not included.'
    }
    $revision = git rev-parse --short HEAD
    if ($LASTEXITCODE -ne 0) { throw 'A first commit is required before backup.' }
    $backupDirectory = Join-Path $projectRoot '.backups'
    New-Item -ItemType Directory -Path $backupDirectory -Force | Out-Null
    $backupId = '{0}-{1}-{2}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), $revision, ([guid]::NewGuid().ToString('N').Substring(0, 8))
    $bundlePath = Join-Path $backupDirectory "$backupId.bundle"
    $archivePath = Join-Path $backupDirectory "$backupId.zip"

    git bundle create $bundlePath --all
    if ($LASTEXITCODE -ne 0) { throw 'Git history backup failed.' }
    git bundle verify $bundlePath
    if ($LASTEXITCODE -ne 0) { throw 'Git history verification failed; do not use this bundle.' }
    git archive --format=zip --output=$archivePath HEAD
    if ($LASTEXITCODE -ne 0) { throw 'Source archive creation failed.' }

    Write-Output "History backup: $bundlePath"
    Write-Output "Source archive: $archivePath"
    Write-Output 'Verified Git bundle. GitHub upload is separate. Ignored files are excluded.'
} finally {
    Pop-Location
}
