param([switch]$BuildOnly,[string]$BuildDirectory='',[switch]$FaultTests)
$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$taskBuild = Join-Path $taskRoot 'build'
if($BuildDirectory){$taskBuild=[IO.Path]::GetFullPath($BuildDirectory)}
$taskGrowth = Join-Path $taskRoot '..\cultivation_core'
New-Item -ItemType Directory -Force -Path $taskBuild | Out-Null
& python -X utf8 (Join-Path $taskGrowth 'tools\compile_catalog.py') --adoption (Join-Path $taskRoot '..\..\docs\game_content\packages\data\content_adoption_v0.14.json') --output (Join-Path $taskBuild 'generated_content.hpp')
if ($LASTEXITCODE -ne 0) { throw 'Content binding failed.' }
& python -X utf8 (Join-Path $taskRoot 'compile_profile.py') --profile (Join-Path $taskRoot 'profile.json') --output (Join-Path $taskBuild 'profile_manifest.json')
if ($LASTEXITCODE -ne 0) { throw 'Shared profile binding failed.' }
$taskVswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$taskVs = & $taskVswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $taskVs) { throw 'MSVC not found.' }
$taskDev = Join-Path $taskVs 'Common7\Tools\VsDevCmd.bat'
$taskSources = @((Join-Path $taskGrowth 'src\content.cpp'),(Join-Path $taskGrowth 'src\core.cpp'),(Join-Path $taskGrowth 'src\save.cpp'),(Join-Path $taskRoot 'cpp\engine.cpp'),(Join-Path $taskRoot 'cpp\bridge.cpp'))
$taskQuoted = ($taskSources | ForEach-Object { '"' + $_ + '"' }) -join ' '
$taskCommand = 'call "' + $taskDev + '" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c++20 /EHsc /W4 /WX /utf-8 /MD /O2 /LD /I"' + (Join-Path $taskGrowth 'include') + '" /I"' + $taskBuild + '" ' + $taskQuoted + ' /Fe:"' + (Join-Path $taskBuild 'shared_world.dll') + '"'
Push-Location $taskBuild
try { & $env:ComSpec /d /c $taskCommand; if ($LASTEXITCODE -ne 0) { throw 'Shared core build failed.' } }
finally { Pop-Location }
if($FaultTests) {
    $taskFaultSources=$taskSources | Where-Object {$_ -notlike '*bridge.cpp'}
    $taskFaultSources+=Join-Path $taskRoot 'cpp/history_faults.cpp'
    $taskFaultQuoted=($taskFaultSources | ForEach-Object {'"'+$_+'"'}) -join ' '
    $taskFaultExe=Join-Path $taskBuild 'history_faults.exe'
    $taskFaultCommand='call "'+$taskDev+'" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c++20 /EHsc /W4 /WX /utf-8 /MD /O2 /I"'+(Join-Path $taskGrowth 'include')+'" /I"'+$taskBuild+'" '+$taskFaultQuoted+' /Fe:"'+$taskFaultExe+'"'
    Push-Location $taskBuild
    try {
        & $env:ComSpec /d /c $taskFaultCommand
        if($LASTEXITCODE -ne 0){throw 'History fault harness build failed'}
        & $taskFaultExe
        if($LASTEXITCODE -ne 0){throw 'History fault harness failed'}
    } finally {Pop-Location}
}
if (-not $BuildOnly) {
    & python -X utf8 -m unittest discover -s (Join-Path $taskRoot 'tests') -v
    if ($LASTEXITCODE -ne 0) { throw 'Shared tests failed.' }
}
