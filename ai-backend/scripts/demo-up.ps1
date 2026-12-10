param(
    [string]$SttPath,
    [string]$OllamaPath,
    [string]$TerminologyPath,
    [ValidateSet('large-v3', 'large-v3-turbo')][string]$SttModel,
    [ValidateRange(1, 65535)][int]$WebPort = 5188,
    [ValidateRange(1, 65535)][int]$AiPort = 28008,
    [switch]$Offline,
    [switch]$ValidateOnly
)
. (Join-Path $PSScriptRoot 'demo-common.ps1')

$settings = Read-DemoConfig
foreach ($key in @('DEMO_DB_PASSWORD', 'DEMO_JWT_SECRET', 'DEMO_API_PEPPER', 'DEMO_AI_KEY')) {
    if (-not $settings.ContainsKey($key)) { $settings[$key] = New-DemoSecret }
}
$parameters = @{
    DEMO_STT_PATH = $SttPath
    DEMO_OLLAMA_PATH = $OllamaPath
    DEMO_TERMINOLOGY_PATH = $TerminologyPath
}
foreach ($key in $parameters.Keys) {
    if ($parameters[$key]) { $settings[$key] = (Resolve-Path -LiteralPath $parameters[$key]).Path }
    if (-not $settings[$key] -or -not (Test-Path -LiteralPath $settings[$key])) {
        throw "Lokasi $key harus diberikan pada setelan demo pertama"
    }
}
if (-not (Test-Path -LiteralPath (Join-Path $settings.DEMO_STT_PATH 'model.bin') -PathType Leaf)) {
    throw 'Snapshot Whisper tidak memiliki model.bin'
}
if (-not (Test-Path -LiteralPath (Join-Path $settings.DEMO_OLLAMA_PATH 'manifests') -PathType Container)) {
    throw 'Cache Ollama tidak memiliki manifest lokal'
}
if (-not (Test-Path -LiteralPath $settings.DEMO_TERMINOLOGY_PATH -PathType Leaf)) {
    throw 'Indeks terminologi demo harus berupa berkas SQLite'
}
if ($SttModel) { $settings.DEMO_STT_MODEL = $SttModel }
if ($PSBoundParameters.ContainsKey('WebPort') -or -not $settings.DEMO_WEB_PORT) { $settings.DEMO_WEB_PORT = "$WebPort" }
if ($PSBoundParameters.ContainsKey('AiPort') -or -not $settings.DEMO_AI_PORT) { $settings.DEMO_AI_PORT = "$AiPort" }
Set-DemoEnvironment $settings
Invoke-DemoCompose @('config', '--quiet')
if ($ValidateOnly) { return }

$null = New-Item -ItemType Directory -Force (Split-Path -Parent $DemoConfig)
$rows = $settings.Keys | Sort-Object | ForEach-Object { "$_=$($settings[$_])" }
[IO.File]::WriteAllLines($DemoConfig, [string[]]$rows, (New-Object Text.UTF8Encoding($false)))
$launch = @('up', '-d', '--wait')
if ($Offline) { $launch += @('--no-build', '--pull', 'never') } else { $launch += '--build' }
Invoke-DemoCompose $launch
Invoke-DemoCompose @('--profile', 'seed', 'run', '--rm', '--no-deps', 'seed')
Wait-DemoWarmup $settings
Write-Output "MedVoice demo tersedia di http://localhost:$($settings.DEMO_WEB_PORT)/ui/"
