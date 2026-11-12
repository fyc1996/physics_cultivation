$ErrorActionPreference='Stop'
$taskRoot=$PSScriptRoot
$taskBuild=Join-Path $taskRoot 'build_fast'
$taskGrowth=Join-Path $taskRoot '../cultivation_core'
$taskVswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$taskVs=& $taskVswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$taskDev=Join-Path $taskVs 'Common7/Tools/VsDevCmd.bat'
$taskSources=@('src/content.cpp','src/core.cpp','src/save.cpp') | ForEach-Object {Join-Path $taskGrowth $_}
$taskSources+=@('cpp/repair_fast/engine.cpp','cpp/repair_fast/fault_test.cpp') | ForEach-Object {Join-Path $taskRoot $_}
$taskQuoted=($taskSources | ForEach-Object {'"'+$_+'"'}) -join ' '
$taskCommand='call "'+$taskDev+'" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c++20 /EHsc /W4 /WX /utf-8 /MD /O2 /I"'+(Join-Path $taskGrowth 'include')+'" /I"'+$taskBuild+'" '+$taskQuoted+' /Fe:"'+(Join-Path $taskBuild 'fault_test.exe')+'"'
Push-Location $taskBuild
try {
    & $env:ComSpec /d /c $taskCommand
    if($LASTEXITCODE -ne 0){throw 'Fault harness compilation failed'}
    & (Join-Path $taskBuild 'fault_test.exe')
    if($LASTEXITCODE -ne 0){throw "Allocation rollback test failed: $LASTEXITCODE"}
}finally{Pop-Location}
