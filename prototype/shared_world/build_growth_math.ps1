param([string]$BuildDirectory='')
$ErrorActionPreference='Stop'
$taskRepo=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$taskBuild=Join-Path $PSScriptRoot 'build_g1math'
if($BuildDirectory){$taskBuild=[IO.Path]::GetFullPath($BuildDirectory)}
New-Item -ItemType Directory -Force -Path $taskBuild | Out-Null
$taskCore=Join-Path $taskRepo 'prototype/cultivation_core'
Push-Location $taskRepo
try {
    & python -X utf8 (Join-Path $taskCore 'tools/compile_catalog.py') --adoption (Join-Path $taskRepo 'docs/game_content/packages/data/content_adoption_v0.14.json') --output (Join-Path $taskBuild 'generated_content.hpp')
    if($LASTEXITCODE -ne 0){throw 'catalog binding failed'}
    & python -X utf8 -m prototype.shared_world.preparation_rules --output (Join-Path $taskBuild 'preparation_content.hpp')
    if($LASTEXITCODE -ne 0){throw 'preparation binding failed'}
} finally {Pop-Location}
$taskVswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$taskVs=& $taskVswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if(-not $taskVs){throw 'MSVC not found'}
$taskDev=Join-Path $taskVs 'Common7/Tools/VsDevCmd.bat'
$taskCommand='call "'+$taskDev+'" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c++20 /EHsc /W4 /WX /utf-8 /MD /O2 /LD /I"'+(Join-Path $taskCore 'include')+'" /I"'+$taskBuild+'" "'+(Join-Path $taskCore 'src/content.cpp')+'" "'+(Join-Path $PSScriptRoot 'cpp/growth_math.cpp')+'" /Fe:"'+(Join-Path $taskBuild 'growth_math.dll')+'"'
Push-Location $taskBuild
try {
    & $env:ComSpec /d /c $taskCommand
    if($LASTEXITCODE -ne 0){throw 'native growth build failed'}
} finally {Pop-Location}
$taskFiles=@('prototype/shared_world/cpp/growth_math.cpp','prototype/shared_world/preparation_rules.py','prototype/cultivation_core/src/content.cpp','prototype/cultivation_core/include/cultivation/content.hpp','docs/game_content/packages/data/content_adoption_v0.14.json')
$taskSources=@{}
foreach($taskFile in $taskFiles){$taskSources[$taskFile]=(Get-FileHash -LiteralPath (Join-Path $taskRepo $taskFile) -Algorithm SHA256).Hash.ToLowerInvariant()}
@{schema='growth-math-deployment/0.1';dll_sha256=(Get-FileHash -LiteralPath (Join-Path $taskBuild 'growth_math.dll') -Algorithm SHA256).Hash.ToLowerInvariant();sources=$taskSources} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $taskBuild 'manifest.json') -Encoding utf8
