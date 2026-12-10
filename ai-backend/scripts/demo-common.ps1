$ErrorActionPreference = 'Stop'
$DemoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$DemoConfig = Join-Path $DemoRoot '.local/demo.env'
$DemoCompose = Join-Path $DemoRoot 'compose.demo.yaml'

function New-DemoSecret {
    $bytes = New-Object byte[] 32
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) } finally { $generator.Dispose() }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}

function Read-DemoConfig {
    $settings = @{}
    if (Test-Path -LiteralPath $DemoConfig) {
        foreach ($line in (Get-Content -LiteralPath $DemoConfig -Encoding UTF8)) {
            if ($line -match '^(DEMO_[A-Z0-9_]+)=(.*)$') { $settings[$Matches[1]] = $Matches[2] }
        }
    }
    return $settings
}

function Set-DemoEnvironment($Settings) {
    foreach ($key in $Settings.Keys) { [Environment]::SetEnvironmentVariable($key, $Settings[$key], 'Process') }
    $env:COMPOSE_FILE = $DemoCompose
    $env:COMPOSE_PROJECT_NAME = 'medvoice-demo'
    $env:COMPOSE_DISABLE_ENV_FILE = '1'
}

function Invoke-DemoCompose([string[]]$Command) {
    & docker compose @Command
    if ($LASTEXITCODE -ne 0) { throw "Perintah Docker Compose gagal dengan exit code $LASTEXITCODE" }
}

function Wait-DemoWarmup($Settings) {
    $base = "http://127.0.0.1:$($Settings.DEMO_AI_PORT)/ai/v1"
    $headers = @{ 'X-AI-Service-Key' = $Settings.DEMO_AI_KEY }
    Invoke-WebRequest -UseBasicParsing -Uri "$base/warmup" -Method Post -Headers $headers -TimeoutSec 15 | Out-Null
    $limit = (Get-Date).AddSeconds(180)
    while ((Get-Date) -lt $limit) {
        $health = Invoke-RestMethod -Uri "$base/health" -Headers $headers -TimeoutSec 10
        if ($health.stt.status -eq 'loaded') { return }
        if ($health.stt.status -eq 'error') { throw 'Model Whisper demo gagal dimuat' }
        Start-Sleep -Seconds 2
    }
    throw 'Whisper demo belum siap setelah 180 detik'
}

function Get-DemoApiKey($Output) {
    $keyLine = $Output | Where-Object { $_ -match '^API KEY .*: (\S+)$' } | Select-Object -Last 1
    if ($keyLine -notmatch '^API KEY .*: (\S+)$') { throw 'Kunci antrean demo tidak diterbitkan' }
    return $Matches[1]
}

function Sync-DemoVisits([int]$Port, [string]$Key) {
    $timezone = [TimeZoneInfo]::FindSystemTimeZoneById('SE Asia Standard Time')
    $date = [TimeZoneInfo]::ConvertTimeFromUtc([DateTime]::UtcNow, $timezone).ToString('yyyy-MM-dd')
    $items = @(
        @{ no_rawat = "$date/FIKTIF-A"; unit = 'Poli Umum'; doctor_simrs_id = 'D-0001'; visit_date = $date; visit_time = '08:00'; patient_name = 'Ahmad Fauzi (fiktif)'; patient_rm = '00-77-10-01'; sex = 'L'; birth_date = '1970-01-01'; complaint = 'Kontrol'; state = 'menunggu' },
        @{ no_rawat = "$date/FIKTIF-B"; unit = 'Poli Umum'; doctor_simrs_id = 'D-0001'; visit_date = $date; visit_time = '08:20'; patient_name = 'Kirana (fiktif)'; patient_rm = '00-77-10-02'; sex = 'P'; birth_date = '2022-01-01'; complaint = 'Demam'; state = 'menunggu' },
        @{ no_rawat = "$date/FIKTIF-C"; unit = 'Poli Umum'; doctor_simrs_id = 'D-0001'; visit_date = $date; visit_time = '08:40'; patient_name = 'Pasien C (fiktif)'; patient_rm = '00-77-10-03'; sex = 'L'; birth_date = '1968-01-01'; complaint = 'Kontrol'; state = 'menunggu' }
    )
    $response = Invoke-RestMethod -Uri "http://localhost:$Port/v1/visits/sync" `
        -Method Post -Headers @{ 'X-API-Key' = $Key } -ContentType 'application/json; charset=utf-8' `
        -Body (@{ items = $items } | ConvertTo-Json -Depth 5 -Compress) -TimeoutSec 15
    if ($response.data.saved -ne 3) { throw 'Tidak semua kunjungan fiktif masuk antrean demo' }
    Write-Output "Antrean demo diperbarui untuk $date dengan tiga kunjungan fiktif."
}
