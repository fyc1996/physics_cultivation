param(
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][string]$Verifier,
    [Parameter(Mandatory)][string]$Anchor,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$VerifierSha256,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$AnchorSha256,
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
function Copy-VerifiedFile {
    param([string]$Source, [string]$Expected, [string]$Destination, [string]$Label)
    $bytes = [System.IO.File]::ReadAllBytes((Get-Item -LiteralPath $Source).FullName)
    $stream = [System.IO.MemoryStream]::new($bytes)
    try {
        if ((Get-FileHash -InputStream $stream -Algorithm SHA256).Hash -ne $Expected) {
            throw "External $Label SHA-256 mismatch"
        }
    } finally {
        $stream.Dispose()
    }
    [System.IO.File]::WriteAllBytes($Destination, $bytes)
}

$verifierCopy = New-TemporaryFile
$anchorCopy = New-TemporaryFile
try {
    Copy-VerifiedFile $Verifier $VerifierSha256 $verifierCopy.FullName 'verifier'
    Copy-VerifiedFile $Anchor $AnchorSha256 $anchorCopy.FullName 'anchor'
    & $Python -I -B $verifierCopy.FullName --root $Root --anchor $anchorCopy.FullName --trusted-sha256 $AnchorSha256
    $status = $LASTEXITCODE
} finally {
    Remove-Item -LiteralPath $verifierCopy.FullName, $anchorCopy.FullName
}
exit $status
