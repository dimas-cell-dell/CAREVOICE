# Satu perintah untuk mereproduksi laporan Dataset-MedVoice-30.
# Contoh: .\scripts\eval30.ps1 -Name baseline-v1-teks -Mode text -Splits train,validation
param(
    [Parameter(Mandatory)][string]$Name,
    [ValidateSet('text', 'audio')][string]$Mode = 'text',
    [string[]]$Splits = @('train', 'validation'),
    [string[]]$Ids = @(),
    [ValidateSet('large-v3-turbo', 'large-v3')][string]$SttModel = 'large-v3-turbo',
    [ValidateSet('v1', 'v2')][string]$ExtractPrompt = 'v1',
    [string]$RuntimeRoot = 'D:\MedVoice-Tools',
    [switch]$Restart
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'eval-ai-up.ps1') -RuntimeRoot $RuntimeRoot -SttModel $SttModel -ExtractPrompt $ExtractPrompt -Restart:$Restart
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $arguments = @('run', '--locked', '--extra', 'stt', 'python', '-m', 'eval.run_eval30',
        '--mode', $Mode, '--name', $Name, '--sample-gpu', '--splits') + $Splits
    if ($Ids.Count) { $arguments += @('--ids') + $Ids }
    & uv.exe @arguments
    if ($LASTEXITCODE) { throw "Evaluasi $Name gagal dengan kode $LASTEXITCODE" }
} finally { Pop-Location }
