# Membuat link HTTPS publik sementara untuk MedVoice yang sedang berjalan (.\dev.ps1), lewat Cloudflare quick tunnel.
#
#   .\share.ps1          nyalakan Vite kedua di port 5175 + terowongan, tampilkan link https://....trycloudflare.com
#   .\stop.ps1           matikan semuanya (termasuk link ini)
#
# Kebutuhan: winget install Cloudflare.cloudflared
# Peringatan: siapa pun yang tahu link dapat membuka halaman login. Pakai hanya dengan data fiktif dan akun contoh,
# dan matikan setelah selesai. Link berubah setiap kali skrip ini dijalankan.
param(
    [int]$SharePort = 5175,
    [int]$GoPort = 8090
)
$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
$runtime = Join-Path $env:LOCALAPPDATA 'medvoice-dev'
$logs = Join-Path $runtime 'logs'
$pidFile = Join-Path $runtime 'pids.json'

if (-not (Test-Path $pidFile)) { throw 'MedVoice belum berjalan. Jalankan .\dev.ps1 dulu.' }
$state = Get-Content $pidFile -Raw | ConvertFrom-Json

$cf = Get-Command cloudflared.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source
if (-not $cf) {
    $cf = Get-ChildItem 'C:\Program Files (x86)\cloudflared\cloudflared.exe', 'C:\Program Files\cloudflared\cloudflared.exe' -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
}
if (-not $cf) { throw 'cloudflared tidak ditemukan. Pasang dulu: winget install Cloudflare.cloudflared' }
$node = (Get-Command node.exe -ErrorAction Stop).Source

# Link lama dari skrip ini dimatikan dulu agar port dan link tidak dobel.
foreach ($name in 'share_web', 'share_tunnel') {
    $old = $state.pids.$name
    if ($old -and (Get-Process -Id $old -ErrorAction SilentlyContinue)) { & taskkill.exe /PID $old /T /F | Out-Null }
}
Start-Sleep -Seconds 1
if (Get-NetTCPConnection -State Listen -LocalPort $SharePort -ErrorAction SilentlyContinue) {
    throw "Port $SharePort sudah dipakai program lain. Pakai port lain dengan -SharePort <nomor>."
}

# Vite kedua khusus link publik: host terowongan diizinkan dan header Host dipertahankan (lihat FE-MEDVOICE/vite.config.js).
# Vite utama di localhost tidak diubah.
$env:DEV_PORT = "$SharePort"
$env:DEV_API_UPSTREAM = "http://127.0.0.1:$GoPort"
$env:DEV_PUBLIC_HOSTS = '.trycloudflare.com'
$web = Start-Process -FilePath $node -ArgumentList 'node_modules/vite/bin/vite.js', '--strictPort' -WorkingDirectory (Join-Path $root 'FE-MEDVOICE') `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'share-web.out.log') -RedirectStandardError (Join-Path $logs 'share-web.err.log')

$tunnelLog = Join-Path $logs 'share-tunnel.log'
Remove-Item $tunnelLog -ErrorAction SilentlyContinue
$tunnel = Start-Process -FilePath $cf -ArgumentList 'tunnel', '--no-autoupdate', '--url', "http://localhost:$SharePort" `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'share-tunnel.out.log') -RedirectStandardError $tunnelLog

# Catat PID agar .\stop.ps1 ikut mematikannya.
$state.pids | Add-Member -NotePropertyName share_web -NotePropertyValue $web.Id -Force
$state.pids | Add-Member -NotePropertyName share_tunnel -NotePropertyValue $tunnel.Id -Force
$state | ConvertTo-Json | Set-Content $pidFile -Encoding UTF8

$url = $null
$limit = (Get-Date).AddSeconds(60)
while (-not $url -and (Get-Date) -lt $limit) {
    Start-Sleep -Seconds 2
    $hit = Select-String -Path $tunnelLog -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($hit) { $url = $hit.Matches[0].Value }
}
if (-not $url) { throw "Terowongan belum memberi link dalam 60 detik (lihat $tunnelLog)." }

Write-Output ''
Write-Output "Link publik MedVoice: $url/ui/"
Write-Output '  Hanya data fiktif. Semua akun contoh memakai kata sandi 12345: siapa pun yang tahu link bisa masuk.'
Write-Output '  Link hidup selama laptop dan .\dev.ps1 menyala. Matikan: .\stop.ps1'
