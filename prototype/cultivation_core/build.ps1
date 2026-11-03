param(
    [ValidateSet('Content','Core','Save','All')][string]$Target = 'All',
    [switch]$Demo, [switch]$Play
)
$ErrorActionPreference = 'Stop'
if ($Demo -and $Play) { throw 'Choose -Demo or -Play.' }
$taskRoot = $PSScriptRoot
$taskBuild = Join-Path $taskRoot 'build'
New-Item -ItemType Directory -Force -Path $taskBuild | Out-Null
$taskAdoption = Join-Path $taskRoot '..\..\docs\game_content\packages\data\content_adoption_v0.14.json'
$taskCompiler = Join-Path $taskRoot 'tools\compile_catalog.py'
if (-not (Test-Path -LiteralPath $taskCompiler)) { throw 'Missing content compiler; cached definitions are not trusted.' }
& python -X utf8 $taskCompiler --adoption $taskAdoption --output (Join-Path $taskBuild 'generated_content.hpp')
if ($LASTEXITCODE -ne 0) { throw 'Content compilation failed.' }
$taskVswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$taskVs = & $taskVswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $taskVs) { throw 'MSVC x64 C++ toolchain not found.' }
$taskDev = Join-Path $taskVs 'Common7\Tools\VsDevCmd.bat'
function Invoke-GrowthTarget([string]$taskName, [string[]]$taskFiles, [string[]]$taskArgs = @()) {
    $taskExe = Join-Path $taskBuild ($taskName + '.exe')
    $taskSources = ($taskFiles | ForEach-Object { '"' + (Join-Path $taskRoot $_) + '"' }) -join ' '
    $taskCommand = 'call "' + $taskDev + '" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c++20 /EHsc /W4 /WX /utf-8 /MTd /Od /I"' + (Join-Path $taskRoot 'include') + '" /I"' + $taskBuild + '" ' + $taskSources + ' /Fe:"' + $taskExe + '"'
    & $env:ComSpec /d /c $taskCommand
    if ($LASTEXITCODE -ne 0) { throw "$taskName compilation failed." }
    & $taskExe @taskArgs
    if ($LASTEXITCODE -ne 0) { throw "$taskName failed." }
}
Push-Location $taskBuild
try {
    if ($Demo -or $Play) {
        $taskArgs = if ($Play) { @('--interactive') } else { @('--scripted') }
        Invoke-GrowthTarget 'cultivation_demo' @('src\content.cpp','src\core.cpp','src\save.cpp','src\main.cpp') $taskArgs
    } else {
        if ($Target -in @('Content','All')) { Invoke-GrowthTarget 'content_tests' @('src\content.cpp','tests\content_tests.cpp') }
        if ($Target -in @('Core','All')) { Invoke-GrowthTarget 'core_tests' @('src\content.cpp','src\core.cpp','tests\core_tests.cpp') }
        if ($Target -in @('Save','All')) { Invoke-GrowthTarget 'save_tests' @('src\content.cpp','src\core.cpp','src\save.cpp','tests\save_tests.cpp') }
    }
} finally { Pop-Location }
