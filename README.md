# FlowOps AI

**Local-first AI workflow automation with accountable human review.**

Version 0.5.0 (Phase 4) adds signed short-lived access tokens, local role-based authorization, authenticated job actor audit, aggregate Prometheus metrics, an optional Grafana operations dashboard and a 31-case diagnostic suite.

FlowOps combines FastAPI, PostgreSQL, LangGraph, Celery, Redis, React, Vite and optional Ollama CPU inference. All tools use fictional read-only data. Approval records a simulated reviewed recommendation; there are no external business actions.

## Windows quick start

Requires Git, Docker Desktop (Linux containers), PowerShell. No host Python, Node, GPU or paid AI account required.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_local.ps1
docker compose up -d --build --wait
docker compose exec api python -m app.auth.bootstrap
```

Open http://127.0.0.1:5175 and sign in with a generated account. Store credentials privately. Swagger: http://127.0.0.1:8002/docs. Use Authorize with the access token from login to exercise protected endpoints. Existing Phase 3 installations must back up first; see [Phase 4 upgrade](docs/phase4.md).

## API and permissions

| Method | Route | Access |
|---|---|---|
| GET | /health, /ready, /metrics | Local public health/aggregate telemetry |
| POST | /api/v1/auth/login | Local credentials |
| GET | /api/v1/auth/me | Any authenticated role |
| GET | /api/v1/workflows | Any authenticated role |
| POST | /api/v1/workflows | Admin, operator |
| DELETE | /api/v1/workflows/{id} | Admin |
| GET | /api/v1/agents/status | Any authenticated role |
| POST | /api/v1/agents/triage | Admin, operator |
| POST | /api/v1/executions | Admin, operator |
| GET | /api/v1/executions, /api/v1/executions/{id} | Any authenticated role |
| POST | /api/v1/jobs | Admin, operator |
| GET | /api/v1/jobs, /api/v1/jobs/{id} | Any authenticated role |
| POST | /api/v1/jobs/{id}/review | Admin, reviewer |
| POST | /api/v1/jobs/{id}/cancel, /api/v1/jobs/{id}/retry | Admin, operator |

All roles share one local workspace; no tenant or record-level isolation. Operator and reviewer are separate roles; admin can do both. No refresh token; sign in again on expiration or page reload.

## Optional provider and monitoring

Keep the Ollama overlay if you already installed the model. To start the core services, Ollama and dashboards:

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml -f compose.observability.yaml up -d --build --wait
```

Prometheus: http://127.0.0.1:9095. Grafana: http://127.0.0.1:3005 (separate admin account, password generated in .env). Browse Dashboards > FlowOps > FlowOps AI — Operations. No monitoring service is necessary for core operation. See [Phase 4](docs/phase4.md) for evaluation commands.

## Validation and release

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
git check-ignore .env
git add .
git diff --cached --check
git status
git commit -m "feat: add authenticated reviews, observability and evaluation"
git tag v0.5.0
```

Only commit and tag after validation. The smoke script runs backend/frontend tests, a frontend build and authenticated integration through the real proxy and background worker, retaining labeled audited jobs and disabling temporary smoke accounts. CI uses deterministic demo mode. Standalone legacy smoke scripts require an admin token; use the Phase 4 smoke instead.

## Operational boundaries

Local development only. Use fictional tickets. Ports bind to loopback; PostgreSQL, Redis and Ollama are internal. JWT secrets and generated passwords stay private. Password reset invalidates tokens for that account; UI logout discards its in-memory token but does not revoke a copied token. Raw queued/running tickets are logically removed when the job terminates; backups/WAL may retain prior data. Crash-interrupted jobs may require cancel/manual retry. No distributed job reconciliation, production TLS, real authorization of business actions, or independent model accuracy claim. Monitoring is aggregate only, not distributed tracing. API counters reset on restart; persisted job counts are database-derived. Grafana has its own authentication and is not integrated with FlowOps roles.

## Shutdown and rollback

Use the same Compose overlays and `down` without `-v` to preserve all volumes. Do not overwrite a populated .env, change the DB password casually, or delete database/model volumes. Migration 4 is forward-only; restore a verified pre-upgrade backup into a separate database/volume for rollback. See [Phase 4](docs/phase4.md). Older versions reject a newer schema.

[Architecture](docs/architecture.md) · [Validation](docs/validation.md) · [Phase 1](docs/phase1.md) · [Phase 2](docs/phase2.md) · [Phase 3](docs/phase3.md) · [Phase 4](docs/phase4.md)
