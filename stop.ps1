# Mematikan semua layanan MedVoice yang dinyalakan .\dev.ps1 (ai-backend, BE, FE, PostgreSQL lokal).
# Data (database, log) tetap tersimpan di %LOCALAPPDATA%\medvoice-dev.
$ErrorActionPreference = 'Continue'   # pg_ctl/taskkill menulis ke stderr; di PowerShell 5.1 itu bukan galat
$runtime = Join-Path $env:LOCALAPPDATA 'medvoice-dev'
$pidFile = Join-Path $runtime 'pids.json'
if (-not (Test-Path $pidFile)) { Write-Output 'MedVoice tidak sedang berjalan.'; return }
$state = Get-Content $pidFile -Raw | ConvertFrom-Json
foreach ($entry in $state.pids.PSObject.Properties) {
    if (Get-Process -Id $entry.Value -ErrorAction SilentlyContinue) {
        # /T: ikut matikan proses anak (uv -> python, dsb.)
        & taskkill.exe /PID $entry.Value /T /F | Out-Null
        Write-Output "  berhenti: $($entry.Name)"
    }
}
$cluster = Join-Path $runtime 'pgdata'
if ($state.pgctl -and (Test-Path $state.pgctl)) {
    & $state.pgctl -D $cluster -m fast stop 2>$null | Out-Null
    Write-Output '  berhenti: postgres'
}
Remove-Item $pidFile
Write-Output 'MedVoice dimatikan.'
