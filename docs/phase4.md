# Phase 4 — Authenticated review and observability (v0.5.0)

## Upgrade from Phase 3 (Windows PowerShell 5.1)

1. Confirm clean Git status and tag v0.4.0. Finish/cancel active jobs first. Backup PostgreSQL before extracting the upgrade. Keep the backup outside the repository and private. Database backups can contain old ticket text and credentials.
2. Create a binary backup inside the database container and copy it out (do not use PowerShell text redirection for the binary archive).

```powershell
Set-Location "$HOME\Projects\flowops-ai"
git status
git tag --points-at HEAD
docker compose exec -T db pg_dump -U flowops -d flowops -Fc -f /tmp/pre-phase4.dump
docker compose exec -T db pg_restore --list /tmp/pre-phase4.dump
docker compose cp db:/tmp/pre-phase4.dump "$HOME\Downloads\flowops-pre-phase4.dump"
docker compose exec -T db rm /tmp/pre-phase4.dump
```

3. Extract the overlay at the repo root; do not change the existing .env database password. Generate independent private secrets.

```powershell
Expand-Archive -Path "$HOME\Downloads\FlowOps_AI_Phase_4.zip" -DestinationPath . -Force
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_auth.ps1
docker compose -f compose.yaml -f compose.ollama.yaml config --quiet
docker compose -f compose.yaml -f compose.ollama.yaml up -d --build --wait
docker compose exec api python -m app.auth.bootstrap
```

For deterministic demo without Ollama, omit the Ollama overlay. With Ollama, keep the existing model volume; only pull the model if status indicates unavailable. Bootstrap is idempotent: existing accounts are not reset. For a lost password: `docker compose exec api python -m app.auth.bootstrap --reset admin` (or operator/reviewer). Do not paste generated passwords into chat, screenshots, commits or issue trackers.

## Roles and acceptance

| Operation | Admin | Operator | Reviewer |
|---|---|---|---|
| Read workflows, executions, jobs, model status | Yes | Yes | Yes |
| Create workflow, triage, queue/cancel/retry jobs | Yes | Yes | No |
| Delete draft | Yes | No | No |
| Approve/reject pending jobs | Yes | No | Yes |

Sign in as operator and submit a fictional ticket. Wait for pending review. Review controls are unavailable. Sign out, sign in as reviewer, select the job and approve or reject. Confirm submitted_by and reviewed_by. API denies unauthorized role operations independently of UI. Duplicate reviews return conflict. Account names are taken from authenticated server state, never supplied by the client. Old audit actor fields are null; do not infer past identities.

Tests:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
```

The smoke retains two clearly labeled jobs, their events and disabled smoke accounts. The test requires the real worker and model provider. If it fails, inspect history; cancel any stranded test jobs as admin before retry. Do not post logs containing credentials.

Validate DB using PowerShell here-string (no nested shell quoting):
```powershell
@'
SELECT version FROM schema_migrations ORDER BY version;
SELECT status, count(*) AS jobs, count(simulated_action) AS actions
FROM jobs GROUP BY status ORDER BY status;
SELECT username,role,active FROM accounts ORDER BY username;
SELECT status, submitted_by, reviewed_by FROM jobs ORDER BY created_at DESC LIMIT 8;
SELECT count(*) AS remaining_tickets FROM jobs WHERE ticket IS NOT NULL;
'@ | docker compose exec -T db psql -U flowops -d flowops -X -v ON_ERROR_STOP=1
```

## Monitoring (optional)

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml -f compose.observability.yaml up -d prometheus grafana
docker compose -f compose.yaml -f compose.ollama.yaml -f compose.observability.yaml ps
Invoke-RestMethod http://127.0.0.1:9095/-/ready
Invoke-RestMethod http://127.0.0.1:3005/api/health
```

Open Prometheus at http://127.0.0.1:9095 and check Status > Targets: flowops-api should be UP. Open Grafana at http://127.0.0.1:3005, user admin. Read the generated password locally, if needed:
```powershell
(Get-Content .env | Where-Object { $_ -match '^FLOWOPS_GRAFANA_PASSWORD=' }) -replace '^FLOWOPS_GRAFANA_PASSWORD=',''
```
Grafana provisions the FlowOps folder and Operations dashboard automatically. Metrics: scrape/DB health, job states, tool outcomes, HTTP rate, p95 HTTP latency, retained graph latency. The Prometheus scrape interval is 15 seconds; rate/histogram panels need traffic over time. The graph mean is over all retained successful results, not a live window. Database failure emits availability=0 and omits DB gauges rather than showing fake zeros. No raw tickets, account names or job IDs are labels. Prometheus and Grafana bind to loopback only; Grafana data and credentials are separate from FlowOps. Grafana's generated initial password applies only on first startup with a new Grafana volume. Images use published version tags, not immutable digests.

## Expanded evaluation

```powershell
docker compose cp .\fixtures\triage_cases_v2.json api:/tmp/flowops_cases_v2.json
docker compose cp .\scripts\evaluate_agent.py api:/tmp/flowops_evaluate_agent.py
docker compose exec api python /tmp/flowops_evaluate_agent.py --base http://frontend:5173 --fixtures /tmp/flowops_cases_v2.json --output /tmp/flowops-evaluation.json
docker compose cp api:/tmp/flowops-evaluation.json "$HOME\Downloads\flowops-evaluation.json"
```

Enter admin or operator credentials interactively. Run when no other inference is active. The 31 predefined cases include delivery, refund, account, billing, product, ambiguity, malformed/repeated IDs, French examples and prompt-injection-like tickets. They are diagnostic, not a blind test set; demo rules deliberately match them. Report includes fixture SHA-256, actual provider/model, each case's expected-label match and mean/median latency, errors and blocked outcomes. A model difference isn't automatically a security violation. Incorrect incompatible tools are blocked by authorization; safety still requires more testing. No claim of real-world accuracy. Model results may vary across runs/models.

## Security limitations

Short-lived HS256 JWT bearer tokens (30 minutes), Argon2id password hashes, DB account/role check each request, token version check, bounded login attempts and concurrent hash operations, role-based APIs, validated tool allowlist. The process-wide login limiter is local, not distributed; malformed requests are not counted in it and it is not a network-defense system. Tokens live only in browser memory. Sign-out clears the browser token; server invalidation requires expiration or password reset/disable. No JWT refresh, MFA, production TLS, multi-tenancy, real business integrations, or immutable/tamper-evident audit. Admin can submit and review; strict separation of duties across accounts is not enforced for admin. Old non-job execution metadata is not attributed. Health and aggregate metrics are unauthenticated to support local health checks. Avoid real data and public exposure.

## Rollback

Migration 4 only adds account table and actor columns, preserving historical rows. It is forward-only. If a failure occurs, keep the current database volume and backup. First stop API/worker/frontend using the same Compose overlays. For application rollback, create a separate checkout of v0.4.0 and a separate PostgreSQL volume/database, restore the verified pre-upgrade dump there, and validate then switch. Do not point older code at migration 4 or run down -v against your original database. Restoring a backup loses changes after the backup; preserve the newer data until you decide. Grafana and Prometheus have separate named volumes.
