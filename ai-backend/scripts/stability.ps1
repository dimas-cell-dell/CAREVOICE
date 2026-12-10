# Uji stabilitas skenario demo A dan B pada konfigurasi demo.
param(
    [string]$Name = 'stabilitas-ab',
    [int]$Runs = 5,
    [ValidateSet('large-v3-turbo', 'large-v3')][string]$SttModel = 'large-v3',
    [string[]]$Only = @(),
    [ValidateRange(1, 4)][int]$Parallel = 1,
    [switch]$RestartOllama,
    [ValidateSet('true', 'false')][string]$ConditionPrevious = 'true',
    [ValidateSet('true', 'false')][string]$SplitSentences = 'false',
    [string]$RuntimeRoot = 'D:\MedVoice-Tools'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'eval-ai-up.ps1') -RuntimeRoot $RuntimeRoot -SttModel $SttModel -Parallel $Parallel -RestartOllama:$RestartOllama -ConditionPrevious $ConditionPrevious -SplitSentences $SplitSentences
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $arguments = @('run', '--locked', '--extra', 'stt', 'python', '-m', 'eval.run_stability',
        '--runs', "$Runs", '--name', $Name)
    if ($Only.Count) { $arguments += @('--only') + $Only }
    & uv.exe @arguments
    if ($LASTEXITCODE) { throw "Uji stabilitas $Name gagal dengan kode $LASTEXITCODE" }
} finally { Pop-Location }
