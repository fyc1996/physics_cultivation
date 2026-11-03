param(
    [Parameter(Mandatory=$true)][string]$RequestPath,
    [Parameter(Mandatory=$true)][string]$ResponsePath,
    [ValidateRange(1,65535)][int]$Port = 18081
)
$ErrorActionPreference = 'Stop'
$taskUtf8 = New-Object System.Text.UTF8Encoding($false)
try {
    $taskView = [IO.File]::ReadAllText($RequestPath, $taskUtf8) | ConvertFrom-Json
    $taskSystem = 'Act as the NPC in this offline cultivation game. Choose one supplied action using your own caution, tool custody and planned work. Seek rental income while protecting your property and your own work. Negotiate when a suitable counteroffer exists. All times are simulation seconds. own_use_at=-1 means no planned tool use. You know only the supplied situation, not the other person''s private money or inventory. Return only JSON {"candidate_id":integer}. Never invent an action. /no_think'
    $taskBody = @{
        model = 'local'
        messages = @(
            @{ role='system'; content=$taskSystem },
            @{ role='user'; content=($taskView | ConvertTo-Json -Depth 8 -Compress) }
        )
        temperature = 0
        max_tokens = 48
        stream = $false
        chat_template_kwargs = @{ enable_thinking=$false }
        response_format = @{ type='json_object' }
    } | ConvertTo-Json -Depth 12 -Compress
    [IO.File]::WriteAllText($ResponsePath+'.prompt.json', $taskBody, $taskUtf8)
    $taskResponse = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v1/chat/completions" -Method Post -ContentType 'application/json; charset=utf-8' -Body ($taskUtf8.GetBytes($taskBody)) -TimeoutSec 10
    [IO.File]::WriteAllText($ResponsePath+'.raw.json', ($taskResponse | ConvertTo-Json -Depth 20), $taskUtf8)
    if ($taskResponse.choices[0].finish_reason -ne 'stop') { throw 'Incomplete model output.' }
    $taskSelected = $taskResponse.choices[0].message.content | ConvertFrom-Json
    if (@($taskSelected.PSObject.Properties).Count -ne 1 -or $taskSelected.candidate_id -isnot [int] -or $taskSelected.candidate_id -notin @($taskView.candidates.id)) {
        throw 'Invalid candidate_id.'
    }
    $taskPromptTokens = [int]$taskResponse.usage.prompt_tokens
    $taskCompletionTokens = [int]$taskResponse.usage.completion_tokens
    [IO.File]::WriteAllText($ResponsePath, "ok`n$($taskSelected.candidate_id)`n$taskPromptTokens`n$taskCompletionTokens`n", $taskUtf8)
} catch {
    [IO.File]::WriteAllText($ResponsePath+'.error.txt', $_.Exception.Message, $taskUtf8)
    [IO.File]::WriteAllText($ResponsePath, "error`n", $taskUtf8)
}
