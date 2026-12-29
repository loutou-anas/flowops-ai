[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)

foreach ($command in @('git', 'docker')) {
    if (-not (Get-Command $command -ErrorAction SilentlyContinue)) {
        throw "Required command not found: $command"
    }
}
docker compose version
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose is not available.' }
docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop in Linux-container mode first.' }

if (-not (Test-Path -LiteralPath '.env')) {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $password = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    $config = (Get-Content -Raw -LiteralPath '.env.example').Replace('replace-with-generated-password', $password)
    [System.IO.File]::WriteAllText((Join-Path (Get-Location) '.env'), $config, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host 'Created .env with a private database password.'
} else {
    Write-Host 'Existing .env preserved.'
}
& "$PSScriptRoot/setup_auth.ps1"
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
Write-Host 'Setup complete. Run docker compose up -d --build --wait.'
