# Architecture (Phase 2)

Browser -> React/Vite (127.0.0.1:5175) -> same-origin Vite proxy -> FastAPI (127.0.0.1:8002) -> PostgreSQL (private Docker network).

The user can create, list and delete workflow definitions. Workflow definitions remain drafts and may be selected as the named context for a fixed graph execution. PostgreSQL stores UUIDs, names, descriptions, status and creation timestamps. Pagination bounds list responses. SQL parameter binding prevents SQL injection in queries. A transactional versioned schema migration runs before the API starts. Liveness does not need the database; readiness does.

No public network exposure, authentication, Redis, Celery or external tool execution in this milestone. The agent playground has a deterministic demo mode and an opt-in private local Ollama service. The developer server is not a production deployment. Credentials remain in .env and the database is only reachable from the Compose network.

## Planned next phases
- Phase 1 (implemented): structured intent classification, simulated read-only business tools, and fixture evaluation.
- Phase 2 (implemented): orchestrated workflows and durable execution records.
- Phase 3: human approval, restricted integrations and background jobs.
- Phase 4: tracing, agent evaluation, safety and security.
- Phase 5: controlled cloud deployment.

## Agent request flow

React -> FastAPI triage -> provider plan -> Pydantic validation -> allowlisted demo read-only tool -> deterministic recommendation and review requirement. The isolated playground does not persist agent records; workflow drafts remain unchanged.

## Phase 2 — bounded graph and audit history

The execution API accepts a workflow draft ID and fictional ticket. The draft is a named handle for one fixed triage graph, not user-defined executable code.

```mermaid
flowchart TD
    A[POST execution] --> B[Insert running record]
    B --> C[Intake]
    C --> D[Classify with configured provider]
    D --> E[Authorize allowed tool and intent]
    E -->|Allowed read tool| F[Read demo evidence]
    E -->|No tool| G[Skip]
    E -->|Incompatible| H[Block]
    F --> I[Deterministic recommendation]
    G --> I
    H --> I
    I --> J[Persist completed result and trace]
    D -->|Provider failure| K[Persist failed result metadata]
```

Execution rows use a nullable foreign key and snapshot the workflow name. Deleting a draft preserves the history. PostgreSQL schema migration 2 is additive and transactional. The graph uses LangGraph StateGraph, no checkpointer and no autonomous agent loop. The shared process-local semaphore limits one agent request at a time across both surfaces; it is not a distributed lock. Persisted traces describe nodes and outcomes, not hidden model reasoning. Read-only fictional evidence is stored in structured results. The API is synchronous and local-only.
