# FlowOps AI
**A local-first AI agent and workflow automation engineering project.**

Version 0.3.0 (Phase 2) adds a bounded LangGraph support triage workflow, conditional tool routing and persistent execution history. The workflow registry, isolated agent playground, optional local Ollama provider, restricted simulated tools and human review requirement remain. Every draft uses the same fixed support triage graph in this release; this is not a general-purpose graph editor.

## Windows quick start

Requires Git, Docker Desktop running Linux containers, and PowerShell. No host Python, Node, GPU or AI account is needed.

Open PowerShell at this directory:
```powershell
git init -b main
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_local.ps1
docker compose up -d --build --wait
docker compose ps
```

Open http://127.0.0.1:5175. The API docs are at http://127.0.0.1:8002/docs. In the UI, create a draft, open Executions, run a fictional support ticket and refresh the persisted history.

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
| POST | /api/v1/executions | Run the fixed graph against a draft and save outcome |
| GET | /api/v1/executions?limit=10&offset=0 | Paginated execution history |
| GET | /api/v1/executions/{id} | Saved result, status and trace |

## Tests

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
```

The script runs 31 backend unit tests, 10 frontend API tests, frontend build and a create/list/delete smoke test through the proxy using PostgreSQL. In default demo mode it also verifies graph execution, persistent trace, safe tools and the audit record retained after deleting the temporary draft. The labeled smoke execution is retained. In Ollama mode, the graph inference check is manual.

## Release checkpoint

```powershell
git check-ignore .env
git add .
git diff --cached --check
git status
git commit -m "feat: orchestrate support triage with LangGraph and execution history"
git tag v0.3.0
```

Only tag after local validation. Create an empty GitHub repo without a README before adding a remote, then push. The CI workflow runs on pushes and pull requests; a green pipeline is not claimed until it actually passes.

## Shutdown and rollback

```powershell
docker compose down
```

This stops containers and retains PostgreSQL data. Do not use `docker compose down -v` unless intentionally destroying disposable data. Stop services before reverting or modifying the schema. Schema migration 2 is forward-only; back up before upgrading. Older releases refuse unexpected schema versions. See [Phase 2](docs/phase2.md) before attempting rollback. Do not overwrite .env or delete volumes as part of a routine update.

Rebuild after source changes: `docker compose up -d --build --wait`.

## Scope and limitations

Local development only; loopback ports and private database network. No authentication or tenant isolation, no production hardening, no automatic business actions, no paid API dependency. Executed results and bounded traces are stored, not the full raw ticket. Structured evidence may include a fictional order identifier. The isolated playground is not persisted. A crash may leave an unfinished record; no resume, retry queue, retention process or real action approval is implemented. Do not share credentials or expose these services publicly. Frontend build is a validation step; development server is the local demo. Python dependencies are pinned to the resolved Linux/Python 3.12 versions, and the frontend includes a package lock. Docker base images are version-tagged rather than pinned by digest.

See [architecture](docs/architecture.md).

## Agent playground

The default provider is deliberately non-AI: deterministic fixture rules. Optional Ollama local inference is the real LLM path. See [Phase 1 upgrade and evaluation](docs/phase1.md).

## Workflow execution

See [Phase 2 upgrade, architecture and verification](docs/phase2.md).
