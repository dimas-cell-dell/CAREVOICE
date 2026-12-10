# Menyalakan layanan AI lokal khusus evaluasi, terpisah dari tumpukan demo.
# Pemakaian: . .\scripts\eval-ai-up.ps1 -RuntimeRoot D:\MedVoice-Tools [-SttModel large-v3] [-Port 28020]
# Skrip di-dot-source agar variabel lingkungan tetap tersedia untuk perintah evaluasi berikutnya.
param(
    [Parameter(Mandatory)][string]$RuntimeRoot,
    [ValidateSet('large-v3-turbo', 'large-v3')][string]$SttModel = 'large-v3-turbo',
    [ValidateRange(1024, 65535)][int]$Port = 28020,
    [ValidateSet('v1', 'v2')][string]$ExtractPrompt = 'v1',
    [ValidateRange(1, 4)][int]$Parallel = 1,
    [ValidateSet('true', 'false')][string]$ConditionPrevious = 'true',
    [ValidateSet('true', 'false')][string]$SplitSentences = 'false',
    [switch]$RestartOllama,
    [switch]$Restart
)
$ErrorActionPreference = 'Stop'
$runtime = (Resolve-Path -LiteralPath $RuntimeRoot).Path
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$work = Join-Path $runtime 'eval30-runs'
$null = New-Item -ItemType Directory -Force -Path $work
$keyFile = Join-Path $work 'service-key.txt'
if (-not (Test-Path -LiteralPath $keyFile)) {
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [IO.File]::WriteAllText($keyFile, [Convert]::ToBase64String($bytes).Replace('+', 'A').Replace('/', 'B'))
}
$env:AI_SERVICE_KEY = (Get-Content -LiteralPath $keyFile -Raw).Trim()
$env:AI_PROVIDER = 'local'
$env:ANALYSIS_PROVIDER = 'ollama'
$env:ALLOW_REMOTE_LLM = 'false'
$env:STT_MODEL = $SttModel
$env:EXTRACT_PROMPT = $ExtractPrompt
$env:ANALYSIS_PARALLEL = "$Parallel"
$env:STT_CONDITION_PREVIOUS = $ConditionPrevious
$env:STT_SPLIT_SENTENCES = $SplitSentences
$env:OLLAMA_NUM_PARALLEL = '3'
$env:STT_MODEL_PATH = Join-Path $runtime "models-ranged/$SttModel"
$env:STT_SCRATCH = Join-Path $runtime 'stt-tmp'
$env:API_HOST_PORT = "$Port"
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = 'true'
$env:OLLAMA_MODELS = Join-Path $runtime 'ollama-models'
$env:UV_CACHE_DIR = Join-Path $runtime 'uv-cache'
$env:UV_PROJECT_ENVIRONMENT = Join-Path $runtime 'ai-venv'
$cuda = Get-ChildItem (Join-Path $runtime 'cuda12/nvidia') -Directory |
    ForEach-Object { Join-Path $_.FullName 'bin' } | Where-Object { Test-Path -LiteralPath $_ }
if ($env:Path -notlike "*cuda12*") { $env:Path = ($cuda -join ';') + ';' + $env:Path }

# Konfigurasi proses yang berjalan dicatat per port. Perubahan model, prompt, kode
# (commit atau berkas belum di-commit) memicu restart agar evaluasi memakai kode terbaru.
$head = (& git -C $repo rev-parse --short HEAD).Trim()
$dirty = [bool](& git -C $repo status --porcelain --untracked-files=no -- app)
$wanted = "$SttModel|$ExtractPrompt|p$Parallel|cond=$ConditionPrevious|split=$SplitSentences|$head|dirty=$dirty"
$configFile = Join-Path $work "ai-$Port.config"

function Test-EvalAi([switch]$Reachable) {
    try {
        $health = Invoke-RestMethod "http://127.0.0.1:$Port/ai/v1/health" -TimeoutSec 3 `
            -Headers @{ 'X-AI-Service-Key' = $env:AI_SERVICE_KEY }
        if ($Reachable) { return $health.stt.model -eq $SttModel }
        $current = if (Test-Path -LiteralPath $configFile) { (Get-Content -LiteralPath $configFile -Raw).Trim() } else { '' }
        return $health.stt.model -eq $SttModel -and $current -eq $wanted
    } catch { return $false }
}

$listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($listener -and ($Restart -or -not (Test-EvalAi))) {
    Stop-Process -Id $listener.OwningProcess -Force
    Start-Sleep -Seconds 2
}
if ($RestartOllama) {
    Get-Process -Name 'ollama*' -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 2
}
try { Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:11434/api/version' -TimeoutSec 3 | Out-Null } catch {
    Start-Process -FilePath (Join-Path $runtime 'ollama-0.40.16/ollama.exe') -ArgumentList 'serve' `
        -WindowStyle Hidden -RedirectStandardOutput (Join-Path $work 'ollama.out.log') `
        -RedirectStandardError (Join-Path $work 'ollama.err.log')
}
if (-not (Test-EvalAi)) {
    Start-Process -FilePath (Get-Command uv.exe).Source -WorkingDirectory $repo -WindowStyle Hidden `
        -ArgumentList @('run', '--locked', '--extra', 'stt', 'python', '-m', 'app') `
        -RedirectStandardOutput (Join-Path $work "ai-$Port.out.log") `
        -RedirectStandardError (Join-Path $work "ai-$Port.err.log")
    $limit = (Get-Date).AddSeconds(120)
    while (-not (Test-EvalAi -Reachable)) {
        if ((Get-Date) -gt $limit) { throw "Layanan AI evaluasi belum menjawab di port $Port" }
        Start-Sleep -Seconds 2
    }
    Set-Content -LiteralPath $configFile -Value $wanted -Encoding ascii
}
Write-Output "Layanan AI evaluasi siap di port $Port ($wanted)"
