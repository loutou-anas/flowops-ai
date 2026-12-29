# FlowOps AI
**A local-first AI agent and workflow automation engineering project.**

Version 0.2.0 (Phase 1) adds a support-ticket agent playground with a deterministic demo provider and opt-in local Ollama structured classification, bounded simulated read-only tools, and mandatory human review. The persistent workflow registry, PostgreSQL data, health checks, Docker Compose and CI remain.

## Windows quick start

Requires Git, Docker Desktop running Linux containers, and PowerShell. No host Python, Node, GPU or AI account is needed.

Open PowerShell at this directory:
```powershell
git init -b main
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_local.ps1
docker compose up -d --build --wait
docker compose ps
```

Open http://127.0.0.1:5175. The API docs are at http://127.0.0.1:8002/docs. In the UI, create a draft, reload, verify persistence, then optionally delete it.

The script creates .env only if it is absent and generates a random database password. Never change the PostgreSQL password in a populated volume without a proper credential rotation. If ports conflict, edit FRONTEND_PORT/API_PORT in the local .env and update your browser URLs; the smoke script uses internal ports.

## API

| Method | Route | Function |
|---|---|---|
| GET | /health | API liveness |
| GET | /ready | DB connectivity and schema readiness |
| GET | /api/v1/workflows?limit=20&offset=0 | List drafts |
| POST | /api/v1/workflows | Create draft with name, optional description |
| DELETE | /api/v1/workflows/{id} | Delete draft |
| GET | /api/v1/agents/status | Provider and model availability |
| POST | /api/v1/agents/triage | Structured ticket analysis + safe read-only demo tool |

## Tests

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
```

The script runs 21 backend unit tests, 7 frontend API tests, frontend build and an actual create/list/delete smoke test through the proxy, using PostgreSQL. In default demo mode it also checks restricted agent behavior.

## Release checkpoint

```powershell
git check-ignore .env
git add .
git diff --cached --check
git status
git commit -m "feat: introduce support triage agent playground"
git tag v0.2.0
```

Only tag after local validation. Create an empty GitHub repo without a README before adding a remote, then push. The CI workflow runs on pushes and pull requests; a green pipeline is not claimed until it actually passes.

## Shutdown and rollback

```powershell
docker compose down
```

This stops containers and retains PostgreSQL data. Do not use `docker compose down -v` unless intentionally destroying disposable data. Stop services before reverting or modifying the schema. Phase 0's versioned schema deliberately refuses unexpected versions. Do not overwrite .env or delete volumes as part of a routine update.

Rebuild after source changes: `docker compose up -d --build --wait`.

## Scope and limitations

Local development only; loopback ports and private database network. No authentication or tenant isolation, no production hardening, no automatic business actions, no paid API dependency. The app persists workflow drafts only; ticket text and agent results are not stored. Do not share credentials or expose these services publicly. Frontend build is a validation step; development server is the local demo. Python dependencies are pinned to the resolved Linux/Python 3.12 versions, and the frontend includes a package lock. Docker base images are version-tagged rather than pinned by digest.

See [architecture](docs/architecture.md).

## Agent playground

The default provider is deliberately non-AI: deterministic fixture rules. Optional Ollama local inference is the real LLM path. See [Phase 1 upgrade and evaluation](docs/phase1.md).
