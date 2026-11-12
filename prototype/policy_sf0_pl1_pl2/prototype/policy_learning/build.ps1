param()
$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$taskBuild = Join-Path $taskRoot 'build'
New-Item -ItemType Directory -Force -Path $taskBuild | Out-Null
$taskVswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$taskVs = & $taskVswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $taskVs) { throw 'MSVC x64 required' }
$taskDev = Join-Path $taskVs 'Common7/Tools/VsDevCmd.bat'
$taskSources = @('native.cpp','frozen/src/core.cpp','frozen/src/npc.cpp','frozen/src/save.cpp') | ForEach-Object { '"' + (Join-Path $taskRoot $_) + '"' }
$taskCommand = 'call "' + $taskDev + '" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /LD /std:c++20 /EHsc /W4 /WX /utf-8 /MD /O2 /I"' + $taskRoot + '/frozen/include" /I"' + $taskRoot + '/vendor/ort" ' + ($taskSources -join ' ') + ' /Fe:"' + $taskBuild + '/policy_native.dll"'
Push-Location $taskBuild
try { & $env:ComSpec /d /c $taskCommand; if ($LASTEXITCODE -ne 0) { throw 'Native build failed' } }
finally { Pop-Location }
