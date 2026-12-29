$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path -LiteralPath '.env')) { throw 'Create .env from .env.example first.' }
$path = Join-Path (Get-Location) '.env'
$config = [System.IO.File]::ReadAllText($path)
foreach ($key in @('FLOWOPS_JWT_SECRET','FLOWOPS_GRAFANA_PASSWORD')) {
    $pattern = "(?m)^" + $key + "=([^\r\n]*)"
    $matches = [regex]::Matches($config,$pattern)
    if ($matches.Count -gt 1) { throw "Duplicate setting: $key" }
    if ($matches.Count -eq 1 -and $matches[0].Groups[1].Value -ne '') {
        if ($matches[0].Groups[1].Value -notmatch '^[0-9a-fA-F]{64}$') { throw "Invalid setting: $key. Expected 64 hexadecimal characters." }
        continue
    }
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $value = $key + '=' + (-join ($bytes | ForEach-Object { $_.ToString('x2') }))
    if ($matches.Count -eq 1) { $config = [regex]::Replace($config,$pattern,$value) }
    else { $config = $config.TrimEnd() + "`r`n" + $value + "`r`n" }
}
[System.IO.File]::WriteAllText($path,$config,(New-Object System.Text.UTF8Encoding($false)))
Write-Host 'Authentication and Grafana secrets prepared. Existing settings preserved.'
