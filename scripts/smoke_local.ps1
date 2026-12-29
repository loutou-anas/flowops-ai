$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
docker compose exec -T api python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
docker compose exec -T frontend npm test
if ($LASTEXITCODE -ne 0) { throw 'Frontend tests failed.' }
docker compose exec -T frontend npm run build
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
# Verify the frontend proxy from the API container.
docker compose exec -T api python -c "import urllib.request; assert urllib.request.urlopen('http://frontend:5173/ready', timeout=5).status == 200"
if ($LASTEXITCODE -ne 0) { throw 'Proxy readiness check failed.' }
# Real authenticated HTTP, database, broker, worker and approval integration.
Get-Content -Raw -LiteralPath '.\scripts\smoke_phase4.py' | docker compose exec -T api python - --base http://frontend:5173
if ($LASTEXITCODE -ne 0) { throw 'Phase 4 integration smoke test failed.' }
Write-Host 'All local software checks passed.'
