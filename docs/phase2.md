# Phase 2 — LangGraph orchestration and run history (v0.3.0)

## Scope

One finite graph, one structured provider inference per successful execution, deterministic authorization and final recommendation. Three branches: dispatch a read-only demo tool, skip tools, or block an incompatible proposal. The existing isolated playground remains. All drafts use this graph; draft descriptions are not model prompts. There is no agent loop, real action execution, dynamic graph editor, authenticated approval workflow, checkpoint/resume or queue. Only fictional tickets.

The execution record starts before inference and stores the terminal result, metadata and trace. A blocked branch may complete successfully with no tool dispatched. A provider failure is persisted as failed. A request with a saved failed record returns HTTP 201 (a resource was created), not a successful business outcome. A crash or failed final write may leave a running record. Inspect history before retrying. No raw ticket field is persisted; demo order identifiers may appear in evidence.

## Upgrade from Phase 1

Use the existing project root and clean v0.2.0 checkout. Validate the backup before extracting the overlay.

```powershell
Set-Location "$HOME\Projects\flowops-ai"
git status
git tag --points-at HEAD
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/flowops-v02.dump'
if ($LASTEXITCODE -ne 0) { throw 'Database backup failed.' }
docker compose exec -T db pg_restore --list /tmp/flowops-v02.dump
if ($LASTEXITCODE -ne 0) { throw 'Invalid backup archive.' }
$Backup = "$HOME\Projects\flowops-v02-$(Get-Date -Format yyyyMMdd-HHmmss).dump"
docker compose cp db:/tmp/flowops-v02.dump $Backup
if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed.' }
Get-Item $Backup
Expand-Archive -Path "$HOME\Downloads\FlowOps_AI_Phase_2.zip" -DestinationPath . -Force
docker compose -f compose.yaml -f compose.ollama.yaml config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration failed.' }
docker compose -f compose.yaml -f compose.ollama.yaml up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw 'Service startup failed. Inspect logs.' }
docker compose ps
```

Use the base compose command instead if intentionally using the deterministic demo provider. The overlay retains existing model and database volumes. Do not replace .env, change passwords, or delete volumes. Protect the backup; it may contain workflow descriptions.

## Validation

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
Invoke-RestMethod http://localhost:8002/health
Invoke-RestMethod http://localhost:8002/ready
Invoke-RestMethod http://localhost:8002/api/v1/agents/status
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT version FROM schema_migrations ORDER BY version"'
```

Expect API 0.3.0, ready, configured provider mode, versions 1 and 2, 31 backend and 10 frontend tests, successful build. Demo smoke retains one labeled record for auditing. With Ollama configured, choose an existing draft in Executions and run the example ticket. Inspect the result, refresh browser, verify history, and test a billing ticket (skip or blocked are valid depending on model choice). The three branch behaviors are explicitly tested by unit tests. Check history after restarting API:

```powershell
docker compose restart api
Invoke-RestMethod http://localhost:8002/api/v1/executions
```

Wait until API responds if restart is still in progress.

## Rollback

Migration 2 creates new execution storage without deleting previous workflows. Migration is transactional and rejects unexpected migration history. Do not use down -v or manually drop tables. To stop the upgraded API and UI while investigating:

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml stop api frontend
docker compose logs --tail=100 api
```

Old v0.2.0 code refuses schema version 2. A true downgrade requires restoring the verified pre-upgrade backup into a separate PostgreSQL database or volume and running the old source against that restore. Keep the original upgraded database for recovery and do not overwrite it. A separate restore is necessary to avoid discarding execution history.

## Release

Commit only after testing the actual Docker environment. Confirm .env is ignored and the previous results document remains intact. Tag v0.3.0 after acceptance.
