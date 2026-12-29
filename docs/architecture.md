# Architecture (Phase 1)

Browser -> React/Vite (127.0.0.1:5175) -> same-origin Vite proxy -> FastAPI (127.0.0.1:8002) -> PostgreSQL (private Docker network).

The user can create, list and delete workflow definitions. All workflows are drafts: they cannot execute. PostgreSQL stores UUIDs, names, descriptions, status and creation timestamps. Pagination bounds list responses. SQL parameter binding prevents SQL injection in queries. A transactional versioned schema migration runs before the API starts. Liveness does not need the database; readiness does.

No public network exposure, authentication, Redis, Celery or external tool execution in this milestone. The agent playground has a deterministic demo mode and an opt-in private local Ollama service. The developer server is not a production deployment. Credentials remain in .env and the database is only reachable from the Compose network.

## Planned next phases
- Phase 1 (implemented): structured intent classification, simulated read-only business tools, and fixture evaluation.
- Phase 2: orchestrated workflows and durable execution records.
- Phase 3: human approval, restricted integrations and background jobs.
- Phase 4: tracing, agent evaluation, safety and security.
- Phase 5: controlled cloud deployment.

## Agent request flow

React -> FastAPI triage -> provider plan -> Pydantic validation -> allowlisted demo read-only tool -> deterministic recommendation and review requirement. No agent records are persisted and workflow drafts remain unchanged.
