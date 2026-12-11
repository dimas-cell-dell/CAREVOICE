# Menjalankan seluruh MedVoice (PostgreSQL + ai-backend + BE-MEDVOICE + FE-MEDVOICE) di laptop tanpa Docker.
#
#   .\dev.ps1            nyalakan semua, lalu buka http://localhost:<port>/ui/
#   .\dev.ps1 -Seed      jalankan juga seed data contoh (fiktif); otomatis pada database baru
#   .\stop.ps1           matikan semua
#
# Kebutuhan: Node, Go 1.27+, dan uv:   winget install GoLang.Go astral-sh.uv
# PostgreSQL 16: dipakai bila sudah terpasang; bila belum, binari portabelnya diunduh otomatis (tanpa layanan Windows).
# Data runtime (database, venv Python, binari Go, log, rahasia acak) disimpan di luar folder repo:
#   %LOCALAPPDATA%\medvoice-dev   (agar tidak ikut tersinkron OneDrive dan tidak ter-commit)
# ai-backend berjalan dengan AI_PROVIDER=fake: alur ujung-ke-ujung hidup tanpa GPU/model. Untuk STT/LLM sungguhan
# lihat ai-backend/README.md dan ai-backend/scripts/demo-up-native.ps1.
param(
    [int]$PostgresPort = 25432,
    [int]$AiPort = 8000,
    [int]$GoPort = 8090,
    [int]$WebPort = 5173,       # bila terpakai, otomatis naik ke port bebas berikutnya
    [switch]$Seed,
    [switch]$NoBrowser
)
# Bukan 'Stop': di PowerShell 5.1 teks stderr program native (progres go/uv/pg_ctl) dianggap galat fatal.
# Kegagalan dicek lewat $LASTEXITCODE di tiap langkah.
$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
$runtime = Join-Path $env:LOCALAPPDATA 'medvoice-dev'
$logs = Join-Path $runtime 'logs'
$pidFile = Join-Path $runtime 'pids.json'
$null = New-Item -ItemType Directory -Force -Path $runtime, $logs, (Join-Path $runtime 'bin'), (Join-Path $runtime 'audio')

function Find-Tool([string]$Name, [string[]]$Candidates) {
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    foreach ($c in $Candidates) {
        $hit = Get-ChildItem -Path $c -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
        if ($hit) { return $hit.FullName }
    }
    throw "$Name tidak ditemukan. Pasang dulu: winget install GoLang.Go astral-sh.uv (Node: winget install OpenJS.NodeJS.LTS)"
}

function Test-PortBusy([int]$Port) {
    [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

function Wait-Http([string]$Url, [hashtable]$Headers = @{}, [int]$Seconds = 120) {
    $limit = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $limit) {
        try { Invoke-WebRequest -UseBasicParsing -Uri $Url -Headers $Headers -TimeoutSec 3 | Out-Null; return } catch { Start-Sleep -Seconds 2 }
    }
    throw "Belum ada jawaban dari $Url (lihat log di $logs)"
}

function Start-Bg([string]$Name, [string]$Exe, [string[]]$Arguments, [string]$Dir) {
    $p = @{
        FilePath = $Exe; WorkingDirectory = $Dir; WindowStyle = 'Hidden'; PassThru = $true
        RedirectStandardOutput = Join-Path $logs "$Name.out.log"
        RedirectStandardError = Join-Path $logs "$Name.err.log"
    }
    if ($Arguments.Count -gt 0) { $p.ArgumentList = $Arguments }
    (Start-Process @p).Id
}

function New-Secret {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes) -replace '[+/=]', 'x'
}

function Save-State($Pids) {
    @{ pids = $Pids; web = $WebPort; postgres = $PostgresPort; pgctl = $pgCtl } | ConvertTo-Json | Set-Content $pidFile -Encoding UTF8
}

# --- sudah berjalan? ---
if (Test-Path $pidFile) {
    $old = Get-Content $pidFile -Raw | ConvertFrom-Json
    $alive = @($old.pids.PSObject.Properties.Value | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })
    if ($alive.Count -gt 0) {
        Write-Output "MedVoice sudah berjalan di http://localhost:$($old.web)/ui/  (matikan dengan .\stop.ps1)"
        if (-not $NoBrowser) { Start-Process "http://localhost:$($old.web)/ui/" }
        return
    }
    Remove-Item $pidFile
}

# --- alat ---
$go = Find-Tool 'go.exe' @('C:\Program Files\Go\bin\go.exe', "$env:LOCALAPPDATA\Programs\Go\bin\go.exe")
$uv = Find-Tool 'uv.exe' @("$env:LOCALAPPDATA\Microsoft\WinGet\Links\uv.exe", "$env:USERPROFILE\.local\bin\uv.exe",
    "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\astral-sh.uv*\uv.exe")
$node = Find-Tool 'node.exe' @('C:\Program Files\nodejs\node.exe')
$pgPortable = Join-Path $runtime 'postgresql-16'
if (-not (Get-Command pg_ctl.exe -ErrorAction SilentlyContinue) -and -not (Test-Path 'C:\Program Files\PostgreSQL\*\bin\pg_ctl.exe') -and
    -not (Test-Path (Join-Path $pgPortable 'bin\pg_ctl.exe'))) {
    # Installer EDB (winget) kadang ditolak 403; ambil binari portabel PostgreSQL 16 dari Maven Central (zonky
    # embedded-postgres, kemasan ulang binari EDB) lalu cocokkan SHA-1-nya.
    Write-Output 'PostgreSQL belum ada: mengunduh binari portabel PostgreSQL 16...'
    $ProgressPreference = 'SilentlyContinue'
    $v = '16.16.0'
    $url = "https://repo1.maven.org/maven2/io/zonky/test/postgres/embedded-postgres-binaries-windows-amd64/$v/embedded-postgres-binaries-windows-amd64-$v.jar"
    $dl = Join-Path $runtime 'downloads'
    $null = New-Item -ItemType Directory -Force -Path $dl, $pgPortable
    $jar = Join-Path $dl "pg-$v.jar"
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $jar -ErrorAction Stop
    $want = (Invoke-WebRequest -UseBasicParsing -Uri "$url.sha1").Content.Trim().ToLower()
    if ((Get-FileHash $jar -Algorithm SHA1).Hash.ToLower() -ne $want) { throw 'SHA-1 unduhan PostgreSQL tidak cocok' }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($jar)
    try {
        $entry = $zip.Entries | Where-Object Name -eq 'postgres-windows-x86_64.txz'
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $dl 'pg.txz'), $true)
    } finally { $zip.Dispose() }
    tar -xf (Join-Path $dl 'pg.txz') -C $pgPortable
    if ($LASTEXITCODE) { throw 'Ekstrak PostgreSQL gagal' }
}
$pgCtl = Find-Tool 'pg_ctl.exe' @('C:\Program Files\PostgreSQL\*\bin\pg_ctl.exe', (Join-Path $pgPortable 'bin\pg_ctl.exe'))
$pgBin = Split-Path $pgCtl

# --- port ---
$cluster = Join-Path $runtime 'pgdata'
$pgRunning = $false
if (Test-Path (Join-Path $cluster 'PG_VERSION')) {
    & $pgCtl -D $cluster status *> $null
    $pgRunning = ($LASTEXITCODE -eq 0)
}
$checks = @(@('ai-backend', $AiPort, '-AiPort'), @('BE-MEDVOICE', $GoPort, '-GoPort'))
if (-not $pgRunning) { $checks += , @('PostgreSQL', $PostgresPort, '-PostgresPort') }
foreach ($c in $checks) {
    if (Test-PortBusy $c[1]) { throw "Port $($c[1]) untuk $($c[0]) sudah dipakai program lain. Pakai port lain dengan $($c[2]) <nomor>." }
}
while (Test-PortBusy $WebPort) { $WebPort++ }

# --- rahasia lokal (acak, dibuat sekali) ---
$secretFile = Join-Path $runtime 'secrets.json'
if (-not (Test-Path $secretFile)) {
    @{ postgres = New-Secret; jwt = New-Secret; pepper = New-Secret; ai = New-Secret } | ConvertTo-Json | Set-Content $secretFile -Encoding UTF8
}
$s = Get-Content $secretFile -Raw | ConvertFrom-Json

# --- PostgreSQL (cluster milik proyek, bukan layanan Windows) ---
$fresh = -not (Test-Path (Join-Path $cluster 'PG_VERSION'))
if ($fresh) {
    Write-Output '[1/4] Membuat database lokal...'
    $pw = Join-Path $runtime 'initdb-pw'
    try {
        [IO.File]::WriteAllText($pw, "$($s.postgres)`n", (New-Object Text.UTF8Encoding($false)))
        & (Join-Path $pgBin 'initdb.exe') -D $cluster -U medvoice -A scram-sha-256 --encoding=UTF8 --locale=C "--pwfile=$pw" | Out-Null
        if ($LASTEXITCODE) { throw 'initdb gagal' }
    } finally { Remove-Item $pw -ErrorAction SilentlyContinue }
}
if (-not $pgRunning) {
    Write-Output '[1/4] Menyalakan PostgreSQL...'
    # Lewat Start-Process dengan output ke berkas: bila dipanggil langsung, postgres mewarisi pipe stdout PowerShell
    # dan skrip menunggu selamanya. Yang ditunggu hanya pg_ctl (-w: sampai server siap), bukan postgres.
    $p = Start-Process -FilePath $pgCtl -WindowStyle Hidden -PassThru `
        -ArgumentList @('-D', "`"$cluster`"", '-l', "`"$(Join-Path $logs 'postgres.log')`"", '-o', "`"-h 127.0.0.1 -p $PostgresPort`"", '-w', 'start') `
        -RedirectStandardOutput (Join-Path $logs 'pg_ctl.out.log') -RedirectStandardError (Join-Path $logs 'pg_ctl.err.log')
    $null = $p.Handle   # simpan handle agar ExitCode terbaca
    $p.WaitForExit()
    if ($p.ExitCode) { throw "PostgreSQL gagal menyala (lihat $logs\postgres.log)" }
}
Save-State ([ordered]@{})   # agar .\stop.ps1 tetap bisa mematikan PostgreSQL bila langkah berikutnya gagal
# Cluster ini khusus MedVoice, jadi database bawaan "postgres" langsung dipakai (binari portabel tidak punya createdb).

# --- lingkungan bersama ---
$env:APP_ENV = 'development'
$env:TIMEZONE = 'Asia/Jakarta'
$env:DATABASE_URL = "postgres://medvoice:$($s.postgres)@127.0.0.1:$PostgresPort/postgres?sslmode=disable"
$env:JWT_SECRET = $s.jwt
$env:API_KEY_PEPPER = $s.pepper
$env:AI_SERVICE_KEY = $s.ai
$env:AI_BACKEND_URL = "http://127.0.0.1:$AiPort"
$env:HTTP_ADDR = "127.0.0.1:$GoPort"
$env:CORS_ALLOWED_ORIGINS = "http://localhost:$WebPort"
$env:AUDIO_DIR = Join-Path $runtime 'audio'
$env:KEEP_AUDIO = 'false'
$env:DOCS_ENABLED = 'true'
$env:SENTRY_DSN = ''
$env:AI_PROVIDER = 'fake'
$env:ANALYSIS_PROVIDER = 'manual'
$env:API_HOST_PORT = "$AiPort"
$env:UV_PROJECT_ENVIRONMENT = Join-Path $runtime 'ai-venv'
$env:DEV_PORT = "$WebPort"
$env:DEV_API_UPSTREAM = "http://127.0.0.1:$GoPort"

# --- build Go + migrasi + seed ---
Write-Output '[2/4] Build BE-MEDVOICE (Go)...'
$bin = Join-Path $runtime 'bin'
Push-Location (Join-Path $root 'BE-MEDVOICE')
try {
    foreach ($b in 'migrate', 'seed', 'server') {
        & $go build -o (Join-Path $bin "$b.exe") "./cmd/$b"
        if ($LASTEXITCODE) { throw "go build ./cmd/$b gagal" }
    }
} finally { Pop-Location }
& (Join-Path $bin 'migrate.exe')
if ($LASTEXITCODE) { throw 'Migrasi database gagal' }
$seedMark = Join-Path $runtime 'seeded'   # seed otomatis sekali, sampai berhasil; ulangi dengan -Seed
if ($Seed -or -not (Test-Path $seedMark)) {
    & (Join-Path $bin 'seed.exe')
    if ($LASTEXITCODE) { throw 'Seed gagal' }
    Set-Content $seedMark (Get-Date -Format o)
}

# --- dependensi Python & Node ---
Write-Output '[3/4] Menyiapkan ai-backend (Python) dan FE-MEDVOICE (Node)...'
Push-Location (Join-Path $root 'ai-backend')
try { & $uv sync --locked; if ($LASTEXITCODE) { throw 'uv sync gagal' } } finally { Pop-Location }
$fe = Join-Path $root 'FE-MEDVOICE'
if (-not (Test-Path (Join-Path $fe 'node_modules\vite'))) {
    Push-Location $fe
    try { npm ci --no-audit --no-fund; if ($LASTEXITCODE) { throw 'npm ci gagal' } } finally { Pop-Location }
}

# --- jalankan layanan ---
Write-Output '[4/4] Menyalakan layanan...'
$pids = [ordered]@{}
$pids.ai = Start-Bg 'ai-backend' $uv @('run', '--locked', 'python', '-m', 'app') (Join-Path $root 'ai-backend')
$pids.go = Start-Bg 'be' (Join-Path $bin 'server.exe') @() $runtime
$pids.web = Start-Bg 'fe' $node @('node_modules/vite/bin/vite.js', '--strictPort') $fe
Save-State $pids

Wait-Http "http://127.0.0.1:$AiPort/ai/v1/health" @{ 'X-AI-Service-Key' = $s.ai }
Wait-Http "http://127.0.0.1:$GoPort/readyz"
Wait-Http "http://localhost:$WebPort/ui/"

$url = "http://localhost:$WebPort/ui/"
Write-Output ''
Write-Output "MedVoice siap: $url"
Write-Output "  BE (Go)     http://127.0.0.1:$GoPort   (Swagger: /swagger/index.html)"
Write-Output "  ai-backend  http://127.0.0.1:$AiPort   (AI_PROVIDER=fake)"
Write-Output "  PostgreSQL  127.0.0.1:$PostgresPort"
Write-Output "  Log         $logs"
Write-Output '  Login contoh (fiktif): username budi (dokter), rina (perawat), superadmin; kata sandi semua akun 12345. Akun lain: BE-MEDVOICE/cmd/seed/main.go'
Write-Output '  Matikan:    .\stop.ps1'
if (-not $NoBrowser) { Start-Process $url }
