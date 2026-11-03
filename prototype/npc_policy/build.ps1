$ErrorActionPreference='Stop'
$policyRoot=$PSScriptRoot
$policyBuild=Join-Path $policyRoot 'build'
New-Item -ItemType Directory -Force -Path $policyBuild | Out-Null
$policyVswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$policyVs=& $policyVswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if(-not $policyVs){throw 'MSVC x64 required'}
$policyDev=Join-Path $policyVs 'Common7/Tools/VsDevCmd.bat'
$policyInclude=Join-Path $policyRoot '../policy_learning/vendor/ort'
$policySource=Join-Path $policyRoot 'native/policy_ort.cpp'
$policyCommand='call "'+$policyDev+'" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /LD /std:c++20 /EHsc /W4 /WX /utf-8 /MD /O2 /I"'+$policyInclude+'" "'+$policySource+'" /Fe:"'+$policyBuild+'/policy_ort.dll"'
Push-Location $policyBuild
try{& $env:ComSpec /d /c $policyCommand;if($LASTEXITCODE -ne 0){throw 'Policy bridge build failed'}}
finally{Pop-Location}
