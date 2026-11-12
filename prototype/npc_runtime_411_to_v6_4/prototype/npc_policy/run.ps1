param(
 [ValidateSet('Test','Train','Play','Audit','BenchmarkGpu')][string]$Mode='Play',
 [string]$Model='',
 [string]$Dataset='prototype/npc_policy/datasets/sp1-repair-v2-long',
 [string]$Output='',
 [ValidateSet('auto','cpu','gpu')][string]$Backend='auto',
 [int]$Population=500,[int]$Hours=24,[int]$Seed=17001,[string]$Resume='', [switch]$BranchOnChange
)
$ErrorActionPreference='Stop'
$policyWorkspace=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$policyGpuPython=Join-Path $policyWorkspace 'prototype/policy_learning/round2/.venv-gpu/Scripts/python.exe'
if(-not (Test-Path -LiteralPath $policyGpuPython)){throw 'GPU training environment missing; follow documented isolated offline setup'}
if(-not $Output){$Output='prototype/npc_policy/runs/'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')+'-'+$Mode}
if(-not $Model -and $Mode -ne 'Play'){$Model='prototype/npc_policy/checkpoints/sp1-v2/manifest.json'}
Push-Location $policyWorkspace
try {
 switch($Mode){
  'Test' {& $policyGpuPython -X utf8 -m unittest discover -s prototype/npc_policy/tests -v}
  'Train' {& $policyGpuPython -X utf8 -m prototype.npc_policy.train --dataset $Dataset --config prototype/npc_policy/configs/sp1_gpu_v1.json --output $Output}
  'Play' {
    $policyArguments=@('-X','utf8','-m','prototype.npc_policy.run','--population',$Population,'--hours',$Hours,'--seed',$Seed,'--backend',$Backend,'--output',$Output)
    if($Model){$policyArguments+=@('--model',$Model)}
    if($Resume){$policyArguments+=@('--resume',$Resume)}
    if($BranchOnChange){$policyArguments+='--branch-on-change'}
    & $policyGpuPython @policyArguments
  }
  'Audit' {& $policyGpuPython -X utf8 -m prototype.npc_policy.evaluate --audit $Output --audit-mode streaming}
  'BenchmarkGpu' {& $policyGpuPython -X utf8 -m prototype.npc_policy.gpu_backend --model $Model --trajectory $Dataset --output $Output}
 }
 if($LASTEXITCODE -ne 0){throw "Policy $Mode failed, exit $LASTEXITCODE"}
}finally{Pop-Location}
