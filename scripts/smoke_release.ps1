[CmdletBinding()]
param([switch]$Ollama,[switch]$Monitoring)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$overlays = @('-f','compose.yaml')
if ($Ollama) { $overlays += @('-f','compose.ollama.yaml') }
if ($Monitoring) { $overlays += @('-f','compose.observability.yaml') }
$overlays += @('-f','compose.release.yaml')
docker compose @overlays config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Release Compose configuration invalid.' }

$api = docker compose @overlays ps -q api
if ($LASTEXITCODE -ne 0 -or -not $api) { throw 'API container not running.' }
$ports = docker inspect --format '{{json .NetworkSettings.Ports}}' $api | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect API ports.' }
foreach ($property in $ports.PSObject.Properties) {
    if ($null -ne $property.Value) { throw 'API port published. Start with release overlay last.' }
}
$front = docker compose @overlays ps -q frontend
if ($LASTEXITCODE -ne 0 -or -not $front) { throw 'Frontend container not running.' }
$bindings = docker inspect --format '{{json .NetworkSettings.Ports}}' $front | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect frontend ports.' }
$publish = @($bindings.'5173/tcp')
if ($publish.Count -ne 1 -or $publish[0].HostIp -ne '127.0.0.1') { throw 'Expected exactly one loopback frontend binding.' }
docker compose @overlays exec -T frontend nginx -t
if ($LASTEXITCODE -ne 0) { throw 'NGINX validation failed.' }
Get-Content -Raw -LiteralPath '.\scripts\smoke_release.py' | docker compose @overlays exec -T api python -
if ($LASTEXITCODE -ne 0) { throw 'Release gateway checks failed.' }
Get-Content -Raw -LiteralPath '.\scripts\smoke_phase4.py' | docker compose @overlays exec -T api python - --base http://frontend:5173
if ($LASTEXITCODE -ne 0) { throw 'Authenticated worker integration failed.' }
Write-Host 'Phase 5 release checks passed.'
