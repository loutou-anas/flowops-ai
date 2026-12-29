# Phase 0 architecture

Browser -> React/Vite (127.0.0.1:5175) -> same-origin Vite proxy -> FastAPI (127.0.0.1:8002) -> PostgreSQL (private Docker network).

The user can create, list and delete workflow definitions. All workflows are drafts: they cannot execute. PostgreSQL stores UUIDs, names, descriptions, status and creation timestamps. Pagination bounds list responses. SQL parameter binding prevents SQL injection in queries. A transactional versioned schema migration runs before the API starts. Liveness does not need the database; readiness does.

No public network exposure, authentication, LLM calls, Redis, Celery or external tool execution in this milestone. The developer server is not a production deployment. Credentials remain in .env and the database is only reachable from the Compose network.

## Planned next phases
- Phase 1: structured intent classification + simulated read-only business tools + evaluated agent.
- Phase 2: orchestrated workflows and durable execution records.
- Phase 3: human approval, restricted integrations and background jobs.
- Phase 4: tracing, agent evaluation, safety and security.
- Phase 5: controlled cloud deployment.
