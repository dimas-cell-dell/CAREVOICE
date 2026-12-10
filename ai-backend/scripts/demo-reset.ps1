param([switch]$ConfirmDatabaseReset)
. (Join-Path $PSScriptRoot 'demo-common.ps1')

if (-not $ConfirmDatabaseReset) { throw 'Gunakan -ConfirmDatabaseReset untuk mengosongkan database demo' }
$settings = Read-DemoConfig
if (-not $settings.DEMO_DB_PASSWORD) { throw 'Setelan demo belum ada. Jalankan demo-up terlebih dahulu.' }
Set-DemoEnvironment $settings

$active = Invoke-DemoCompose @('ps', '--status', 'running', '--quiet', 'postgres')
if (-not $active) { throw 'PostgreSQL medvoice-demo belum berjalan' }
$project = & docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' $active
if ($LASTEXITCODE -ne 0 -or $project -ne 'medvoice-demo') { throw 'Proyek database tidak cocok' }

Invoke-DemoCompose @('stop', 'app')
Invoke-DemoCompose @('rm', '-f', '-s', 'migrate')
$backend = (Resolve-Path (Join-Path $DemoRoot '../BE-MEDVOICE')).Path
& make -C $backend fresh CONFIRM=ya
if ($LASTEXITCODE -ne 0) { throw 'Reset database demo gagal' }

$output = Invoke-DemoCompose @('exec', '-T', 'app', '/app/admin', 'create-key', '-label', 'antrean-demo', 'rs-saya')
Sync-DemoVisits $settings.DEMO_WEB_PORT (Get-DemoApiKey $output)
