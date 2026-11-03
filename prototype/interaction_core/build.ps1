param(
    [switch]$Demo, [switch]$Play, [switch]$BuildOnly, [switch]$Rules,
    [string]$ServerPath = 'D:\AI\gpu_inference_validation\tools\llama-server.exe',
    [string]$ModelPath = 'D:\AI\gpu_inference_validation\models\Qwen3-4B-Q4_K_M.gguf'
)
$ErrorActionPreference = 'Stop'
if ($Demo -and $Play) { throw 'Choose either -Demo or -Play.' }
$taskRoot = $PSScriptRoot
$taskBuild = Join-Path $taskRoot 'build'
New-Item -ItemType Directory -Force -Path $taskBuild | Out-Null
$taskVswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (-not (Test-Path -LiteralPath $taskVswhere)) { throw 'Visual Studio Installer / vswhere not found.' }
$taskVs = & $taskVswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $taskVs) { throw 'MSVC C++ toolchain not found.' }
$taskDev = Join-Path $taskVs 'Common7\Tools\VsDevCmd.bat'
$taskInclude = Join-Path $taskRoot 'include'
function Invoke-InteractionTarget([string]$taskName, [string]$taskEntry, [string[]]$taskProgramArgs = @()) {
    $taskSources = @('src\core.cpp','src\save.cpp','src\console.cpp','src\npc.cpp','src\model.cpp',$taskEntry) | ForEach-Object { Join-Path $taskRoot $_ }
    $taskExe = Join-Path $taskBuild ($taskName + '.exe')
    $taskQuotedSources = ($taskSources | ForEach-Object { '"' + $_ + '"' }) -join ' '
    $taskCommand = 'call "' + $taskDev + '" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c++20 /EHsc /W4 /WX /utf-8 /MTd /Od /I"' + $taskInclude + '" ' + $taskQuotedSources + ' /Fe:"' + $taskExe + '"'
    & $env:ComSpec /d /c $taskCommand
    if ($LASTEXITCODE -ne 0) { throw "C++ build failed (exit $LASTEXITCODE)." }
    if (-not $BuildOnly) {
        if ($Play -and -not $Rules) {
            & (Join-Path $taskRoot 'scripts\run_local.ps1') -ExecutablePath $taskExe -ServerPath $ServerPath -ModelPath $ModelPath
        } else { & $taskExe @taskProgramArgs }
        if ($LASTEXITCODE -ne 0) { throw "$taskName failed (exit $LASTEXITCODE)." }
    }
}
$taskPreviousEncoding = [Console]::OutputEncoding
Push-Location $taskBuild
try {
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
    if ($Play) { Invoke-InteractionTarget 'interaction_demo' 'src\main.cpp' @('--interactive') }
    elseif ($Demo) { Invoke-InteractionTarget 'interaction_demo' 'src\main.cpp' }
    else {
        Invoke-InteractionTarget 'core_tests' 'tests\core_tests.cpp'
        Invoke-InteractionTarget 'console_tests' 'tests\console_tests.cpp'
        Invoke-InteractionTarget 'npc_tests' 'tests\npc_tests.cpp'
        Invoke-InteractionTarget 'model_tests' 'tests\model_tests.cpp'
    }
} finally {
    [Console]::OutputEncoding = $taskPreviousEncoding
    Pop-Location
}
