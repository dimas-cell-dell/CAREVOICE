# Bandingkan large-v3-turbo dan large-v3 pada token klinis split validation.
param(
    [string]$RuntimeRoot = 'D:\MedVoice-Tools',
    [string[]]$Splits = @('validation'),
    [string[]]$Models = @('large-v3-turbo', 'large-v3'),
    [ValidateSet('true', 'false')][string]$ConditionPrevious = 'true',
    [ValidateSet('true', 'false')][string]$SplitSentences = 'false',
    [string]$Suffix = ''
)
$ErrorActionPreference = 'Stop'
foreach ($model in $Models) {
    . (Join-Path $PSScriptRoot 'eval-ai-up.ps1') -RuntimeRoot $RuntimeRoot -SttModel $model -ConditionPrevious $ConditionPrevious -SplitSentences $SplitSentences
    Push-Location (Join-Path $PSScriptRoot '..')
    try {
        & uv.exe run --locked --extra stt python -m eval.compare_stt --name "stt-$model$Suffix" --splits @Splits
        if ($LASTEXITCODE) { throw "Perbandingan STT $model gagal" }
    } finally { Pop-Location }
}
