# Phase 5 — local release and reproducible deployment

## Scope

Upgrade a clean v0.5.0 checkout to v0.6.0. New release images use a static compiled frontend and runtime-only Python backend. Keep all existing data, accounts, model weights and monitoring volumes. No database migration; schema stays at version 4.

Docker Compose >= 2.24.4 is required for custom merge tags. PowerShell commands below assume an existing Windows installation with Ollama and monitoring, as in the validated Phase 4 setup. Omit the optional overlays/flags when not using them.

## 1. Checkpoint and backup

From the existing repository, verify a clean worktree and v0.5.0 tag. Let queued/running jobs finish before replacing containers. Run:

```powershell
Set-Location "$HOME\Projects\flowops-ai"
git status
git tag --points-at HEAD
$BackupDir = Join-Path $HOME ("FlowOpsBackups\" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force $BackupDir | Out-Null
docker compose exec -T db pg_dump -U flowops -d flowops -Fc -f /tmp/pre-phase5.dump
if ($LASTEXITCODE -ne 0) { throw "Backup failed" }
docker compose exec -T db pg_restore -l /tmp/pre-phase5.dump
if ($LASTEXITCODE -ne 0) { throw "Backup listing failed" }
docker compose cp db:/tmp/pre-phase5.dump (Join-Path $BackupDir "pre-phase5.dump")
if ($LASTEXITCODE -ne 0) { throw "Backup copy failed" }
docker compose exec -T db rm -f /tmp/pre-phase5.dump
Get-Item (Join-Path $BackupDir "pre-phase5.dump")
```

This assumes the existing database/user are both flowops. A listing verifies archive readability, not a full restore rehearsal. Store the backup privately: it contains account password hashes and historic records. Keep your existing .env separate and private. Do not overwrite it with .env.example.

Extract the Phase 5 upgrade archive into the repository after backup. Optional environment settings default to RELEASE_PORT=8088 and FLOWOPS_OLLAMA_MODEL=qwen2.5:1.5b and need not be added to an existing .env.

## 2. Development regression

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml -f compose.observability.yaml config --quiet
docker compose -f compose.yaml -f compose.ollama.yaml -f compose.observability.yaml up -d --build --wait --wait-timeout 180
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
```

This runs the development backend tests, frontend tests/build and real authenticated worker integration. Do not continue if any step errors.

## 3. Release startup

```powershell
$Release = @('-f','compose.yaml','-f','compose.ollama.yaml','-f','compose.observability.yaml','-f','compose.release.yaml')
docker compose @Release config --quiet
docker compose @Release up -d --build --wait --wait-timeout 180
docker compose @Release ps
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_release.ps1 -Ollama -Monitoring
```

Open http://localhost:8088 and use your existing accounts. Swagger and /metrics are deliberately unavailable at the gateway; the API's old host port is removed. Grafana remains at http://localhost:3005 and Prometheus at http://localhost:9095. Grafana uses its separate administrator account. No new account bootstrap is needed for existing users.

Both smoke runs create one approved and one rejected diagnostic job and retain audit history. Their temporary workflow drafts are deleted and their temporary users disabled. Do not compare absolute job totals with the pre-upgrade counts.

## 4. Optional evaluation repeat

The original Phase 4 report remains in docs/phase4_evaluation.json. Evaluate the same model/fixtures through the release proxy, or intentionally select another installed local model. The optional model setting affects both API and worker; changing it requires recreating both services. Do not change it until the current release is validated. Large models may exceed the existing 6 GiB Ollama memory cap.

```powershell
docker compose cp .\fixtures\triage_cases_v2.json api:/tmp/flowops_cases_v2.json
docker compose cp .\scripts\evaluate_agent.py api:/tmp/flowops_evaluate_agent.py
docker compose exec api python /tmp/flowops_evaluate_agent.py --base http://frontend:5173 --fixtures /tmp/flowops_cases_v2.json --output /tmp/flowops-phase5.json
docker compose cp api:/tmp/flowops-phase5.json .\docs\phase5_evaluation.json
docker compose cp .\docs\phase4_evaluation.json api:/tmp/flowops-phase4.json
docker compose cp .\scripts\compare_evaluations.py api:/tmp/flowops_compare.py
docker compose exec -T api python /tmp/flowops_compare.py /tmp/flowops-phase4.json /tmp/flowops-phase5.json --output /tmp/flowops-comparison.json
docker compose cp api:/tmp/flowops-comparison.json .\docs\phase5_comparison.json
```

Enter operator and its password only at the local prompt. An incomplete match is diagnostic, not a software failure. The evaluator requires zero runtime errors and a review flag on every case. Comparison rejects different fixture hashes or case IDs; use exact original fixture bytes, not rewritten fixtures. A timing difference may reflect system load or warm-up. Do not claim independent accuracy.

## 5. Acceptance and tag

- Development tests pass (52 backend, 17 frontend).
- Release checks pass; API does not publish a port; frontend is bound to loopback only.
- The login screen works including browser autofill. Sign in as operator, submit a fictional job, log out, sign in as reviewer, approve or reject, and inspect the actor and graph trace.
- Existing workflows, execution history and account access remain intact.
- Prometheus target flowops-api remains UP and Grafana panels receive data.
- Check database schema versions 1–4 and confirm zero actions on rejected jobs, zero outstanding temporary tickets after all jobs complete.
- .env and backups are not staged. Review the staged files and tag after acceptance.

```powershell
git check-ignore .env
git add .
git add --renormalize .
git diff --cached --check
git diff --cached --stat
git status
git commit -m "feat: package production-style local release and deployment validation"
if ($LASTEXITCODE -ne 0) { throw "Commit failed" }
git tag v0.6.0
git status
```

## 6. Rollback

To switch back to the Vite development runtime, remove the release overlay from the startup command (keeping the other overlays):

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml -f compose.observability.yaml up -d --build --wait --wait-timeout 180
```

This restores ports 5175 and 8002 without deleting volumes. Keep the same project name. To stop all containers while retaining named volumes:

```powershell
docker compose @Release down
```

Never use down -v on the real workspace. Keep the v0.5.0 tag and make a separate checkout if you need its source. Phase 5 has no schema changes; restoring a database backup is only necessary for actual data loss/corruption and should be rehearsed into a separate volume first.

## Deployment limits

This is not a public-facing cloud deployment. All published endpoints remain on loopback. A remote deployment needs a separate design for TLS, secrets and key rotation, firewall/network segmentation, backup scheduling and restore rehearsal, vulnerability scanning and patched/digest-pinned images, account controls, data isolation, retention, concurrency and failure recovery. No real refunds, emails, transfers or account changes are performed.
