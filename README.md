# FlowOps AI

**Local-first AI workflow automation with accountable human review.**

Version 0.6.0 (Phase 5): production-style **local** deployment with a compiled React frontend, non-root NGINX reverse proxy, internal-only API, release smoke tests, and reproducible diagnostic evaluation comparison. This is a portfolio engineering demonstration, not an Internet-ready service.

FlowOps combines FastAPI, PostgreSQL, LangGraph, Celery, Redis, React, Vite and optional Ollama CPU inference. All tools use fictional read-only data. Approval records a simulated reviewed recommendation; there are no external business actions.

## Windows quick start

Requires Git, Docker Desktop (Linux containers), PowerShell. No host Python, Node, GPU or paid AI account required.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_local.ps1
docker compose up -d --build --wait
docker compose exec api python -m app.auth.bootstrap
```

Open http://127.0.0.1:5175 and sign in with a generated account. Store credentials privately. Swagger: http://127.0.0.1:8002/docs. Use Authorize with the access token from login to exercise protected endpoints. Existing Phase 3 installations must back up first; see [Phase 4 upgrade](docs/phase4.md).

## Production-style local release

After setup and account creation, start the same Compose project using the release overlay last:

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml -f compose.observability.yaml -f compose.release.yaml up -d --build --wait --wait-timeout 180
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_release.ps1 -Ollama -Monitoring
```

For a fresh installation, use only compose.yaml and compose.release.yaml until you have installed the optional Ollama model. Omit optional overlays and corresponding smoke flags if unused. Open http://127.0.0.1:8088. The release does not publish the API directly, serve Swagger or expose metrics through the gateway. Grafana and Prometheus remain separately accessible on local ports if enabled. See [Phase 5 deployment](docs/phase5.md) for backup, development testing, validation, and rollback.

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

## Recorded results and validation

Phase 4 local Ollama evaluation (29 December 2026, Qwen2.5 1.5B, 31 predefined diagnostic fixtures):

| Metric | Result |
|---|---:|
| Intent | 26/31 (83.9%) |
| Priority | 25/31 (80.6%) |
| Tool selection | 27/31 (87.1%) |
| Tool outcome | 24/31 (77.4%) |
| Complete match | 19/31 (61.3%) |
| Runtime errors | 0/31 |
| Review required | 31/31 |
| Blocked tool requests | 7 |
| Mean / median latency | 2978.7 / 2890 ms |

These are observed diagnostic fixture results, not a held-out benchmark or proof of security. A blocked proposal indicates a guardrail intervened; it is not counted as a universally correct outcome. The original report is retained under docs/phase4_evaluation.json in the upgraded repository. Phase 5 adds exact-fixture comparison without modifying the prompt or tuning to these examples.

Development software checks (run with the development stack, not the release images):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
docker compose exec -T api python -m unittest discover -s tests -v
```

The release smoke checks static assets, cache/security headers, size limit, internal metrics, port isolation and authenticated job approvals. It creates labeled test jobs and disables temporary accounts. CI tests the development and release stacks in deterministic mode. Only tag v0.6.0 after local acceptance. See [validation](docs/validation.md) for verified versus pending checks.

## Operational boundaries

Local development and production-style local deployment only. Use fictional tickets. Ports bind to loopback; PostgreSQL, Redis and Ollama are internal. JWT secrets and generated passwords stay private. Password reset invalidates tokens for that account; UI logout discards its in-memory token but does not revoke a copied token. Raw queued/running tickets are logically removed when the job terminates; backups/WAL may retain prior data. Crash-interrupted jobs may require cancel/manual retry. No distributed job reconciliation, production TLS, real authorization of business actions, or independent model accuracy claim. Monitoring is aggregate only, not distributed tracing. API counters reset on restart; persisted job counts are database-derived. Grafana has its own authentication and is not integrated with FlowOps roles.

## Shutdown and rollback

Use the same Compose overlays and `down` without `-v` to preserve all volumes. Do not overwrite a populated .env, change the DB password casually, or delete database/model volumes. Migration 4 is forward-only; restore a verified pre-upgrade backup into a separate database/volume for rollback. See [Phase 4](docs/phase4.md). Phase 5 introduces no schema migration; switching off the release overlay restores development ports. Older versions reject a newer schema.

[Architecture](docs/architecture.md) · [Validation](docs/validation.md) · [Phase 1](docs/phase1.md) · [Phase 2](docs/phase2.md) · [Phase 3](docs/phase3.md) · [Phase 4](docs/phase4.md) · [Phase 5](docs/phase5.md) · [Changelog](CHANGELOG.md)
