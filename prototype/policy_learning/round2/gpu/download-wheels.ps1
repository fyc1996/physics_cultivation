# Explicit official-PyPI downloads with byte-count/hash checks and per-file retry.
# Used because this session's pip HTTP transfers occasionally returned short files.
$ErrorActionPreference = 'Stop'
$wheelDirectory = Join-Path $PSScriptRoot 'wheels'
New-Item -ItemType Directory -Path $wheelDirectory -Force | Out-Null
$packages = @(
    'torch-directml/0.2.5.dev240914', 'numpy/1.26.4', 'torch/2.4.1',
    'torchvision/0.19.1', 'pillow/13.0.0', 'typing-extensions/4.16.0',
    'filelock/4.2.4', 'fsspec/2026.9.0', 'jinja2/3.1.6', 'networkx/3.7',
    'setuptools/84.2.1', 'sympy/1.14.0', 'MarkupSafe/3.0.4', 'mpmath/1.3.0'
)
$manifest = @()
foreach ($package in $packages) {
    $metadata = Invoke-RestMethod ('https://pypi.org/pypi/' + $package + '/json')
    $files = @($metadata.urls | Where-Object {
        $_.filename -match '(cp312-cp312-win_amd64|py3-none-any|py2.py3-none-any)\.whl$'
    })
    if ($files.Count -ne 1) { throw "Expected one Windows/Python3.12 wheel for $package; got $($files.Count)" }
    $file = $files[0]
    $destination = Join-Path $wheelDirectory $file.filename
    $part = $destination + '.part'
    $verified = $false
    for ($attempt = 1; $attempt -le 4; $attempt++) {
        if (Test-Path -LiteralPath $destination) {
            $actual = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
            if ($actual -eq $file.digests.sha256 -and (Get-Item -LiteralPath $destination).Length -eq $file.size) {
                $verified = $true
                break
            }
        }
        Write-Output "Downloading $($file.filename) attempt=$attempt expected_bytes=$($file.size)"
        Invoke-WebRequest -UseBasicParsing -Uri $file.url -OutFile $part
        $actual = (Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash
        $length = (Get-Item -LiteralPath $part).Length
        if ($actual -eq $file.digests.sha256 -and $length -eq $file.size) {
            Move-Item -LiteralPath $part -Destination $destination -Force
            $verified = $true
            break
        }
        Write-Output "Rejected short/mismatched file bytes=$length sha256=$actual"
        Remove-Item -LiteralPath $part
    }
    if (-not $verified) { throw "Could not download verified $package after retries" }
    Write-Output "VERIFIED $($file.filename) sha256=$($file.digests.sha256)"
    $manifest += [PSCustomObject]@{
        package=$package; filename=$file.filename; url=$file.url
        bytes=$file.size; sha256=$file.digests.sha256
    }
    $manifest | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'wheel-manifest.json') -Encoding utf8
}
