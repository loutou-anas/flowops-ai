# Phase 3 — asynchronous jobs and local human review (v0.4.0)

## Architecture and boundaries

A new job path uses a single Celery worker, private Redis broker and PostgreSQL as the authoritative state and audit store. Previous synchronous executions and the playground remain unchanged in purpose. Submit a workflow draft and fictional ticket, get a job ID immediately, then poll the job until pending review. The backend accepts only approve/reject. Approving records one fixed simulated action (record_reviewed_recommendation) in the same transaction as the audit event. Rejecting records no action. No actual refund, message, account operation or external integration exists.

Jobs: queued -> running -> pending_review -> approved/rejected; queued/running may be cancelled; failures are recorded. Retry failed/cancelled jobs with a re-entered ticket, creating a new linked attempt; maximum three attempts, one successor per job. Cancellation clears queued data and fences any later worker result, but does not forcibly interrupt an active inference call.

The worker receives UUIDs only over Redis. A temporary ticket is persisted in PostgreSQL while queued/running so the worker can fetch it. It is logically cleared on finish/fail/cancel; database WAL, backups and interrupted records may still contain it. Only fictional tickets. Review is local and unauthenticated; there is no real identity or authorization layer. Job and state events are retained without a retention policy. One worker process is configured and Ollama is limited to one parallel inference. Synchronous playground calls are not coordinated with the worker via a distributed lock.

PostgreSQL state and Redis publish are not an atomic distributed transaction. If interrupted between them, a job may remain queued. Hard worker failure or inability to finalize may leave running. Refresh, confirm interruption, cancel the stale job and retry with a new ticket. This release does not promise exactly-once delivery, autonomous retries, timeout-based recovery or graph checkpointing. State transitions fence duplicate claim/review requests; no real action is executed.

## Upgrade from v0.3.0

Verify clean tag and save a pre-migration dump outside Git. Keep the existing .env and model/data volumes.

```powershell
Set-Location "$HOME\Projects\flowops-ai"
git status
git tag --points-at HEAD
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/flowops-v03.dump'
if ($LASTEXITCODE -ne 0) { throw 'Backup failed.' }
docker compose exec -T db pg_restore --list /tmp/flowops-v03.dump
if ($LASTEXITCODE -ne 0) { throw 'Backup archive invalid.' }
$Backup = "$HOME\Projects\flowops-v03-$(Get-Date -Format yyyyMMdd-HHmmss).dump"
docker compose cp db:/tmp/flowops-v03.dump $Backup
if ($LASTEXITCODE -ne 0) { throw 'Backup copy failed.' }
Get-Item $Backup
Expand-Archive -Path "$HOME\Downloads\FlowOps_AI_Phase_3.zip" -DestinationPath . -Force
docker compose -f compose.yaml -f compose.ollama.yaml config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration invalid.' }
docker compose -f compose.yaml -f compose.ollama.yaml up -d --build --wait
if ($LASTEXITCODE -ne 0) { throw 'Container startup failed. Inspect logs.' }
docker compose ps
```

Base Compose alone uses deterministic demo in both API and worker. The Ollama overlay configures both services for the same existing local model. Redis and worker add two services, with no exposed Redis port. No new .env fields required.

## Verify

```powershell
Invoke-RestMethod http://localhost:8002/health
Invoke-RestMethod http://localhost:8002/ready
Invoke-RestMethod http://localhost:8002/api/v1/agents/status | Format-List
docker compose exec -T redis redis-cli ping
docker compose logs --tail=40 worker
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
```

Expect 0.4.0, Redis PONG, worker ready, 41 backend / 14 frontend tests, production build and actual background job approval/rejection integration. The smoke test uses two fictional job records and deletes its temporary workflow, retaining labeled audit rows. It may take longer on CPU. If a test fails, inspect logs before retrying.

Open http://localhost:5175/#jobs, choose the original support draft, queue the fictional order ticket and inspect the pending_review result. Approve simulation. Submit a second fictional billing request and reject. Verify no simulated action in the rejected job and the audit state history in the approved job. Reload and inspect history.

Verify schema migration versions:

```powershell
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT version FROM schema_migrations ORDER BY version"'
```

Expect 1, 2, 3. Prior execution records should be visible under Executions.

## Rollback

Migration 3 is additive and transactional; v0.3.0 refuses later schemas. Do not delete volumes or run down -v. If troubleshooting, stop new worker/API/frontend before touching data:

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml stop worker api frontend
docker compose logs --tail=100 worker api
```

True downgrade requires restoring the verified pre-upgrade dump into a separate PostgreSQL volume or database, then using the old source against that restore. Keep the migrated volume and audit data intact; Redis queue belongs to the migrated environment and must not be replayed against an older schema.

Only commit and tag after Docker acceptance.
