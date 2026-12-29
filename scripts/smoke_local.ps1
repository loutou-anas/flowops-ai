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
# Run the full integration test with container Python; no host Python required.
Get-Content -Raw -LiteralPath '.\scripts\smoke.py' | docker compose exec -T api python - --base http://frontend:5173
if ($LASTEXITCODE -ne 0) { throw 'Integration smoke test failed.' }
# Real asynchronous path, including actual Ollama if configured.
Get-Content -Raw -LiteralPath '.\scripts\smoke_jobs.py' | docker compose exec -T api python - --base http://frontend:5173
if ($LASTEXITCODE -ne 0) { throw 'Background job integration test failed.' }
Write-Host 'All local software checks passed.'
