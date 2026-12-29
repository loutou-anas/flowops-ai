# Architecture (Phase 3)

Browser -> React/Vite (127.0.0.1:5175) -> same-origin Vite proxy -> FastAPI (127.0.0.1:8002) -> PostgreSQL (private Docker network).

The user can create, list and delete workflow definitions. Workflow definitions remain drafts and may be selected as the named context for a fixed graph execution. PostgreSQL stores UUIDs, names, descriptions, status and creation timestamps. Pagination bounds list responses. SQL parameter binding prevents SQL injection in queries. A transactional versioned schema migration runs before the API starts. Liveness does not need the database; readiness does.

No public network exposure, authentication or external tool execution. Redis and Celery serve the separate background job path. The agent playground has a deterministic demo mode and an opt-in private local Ollama service. The developer server is not a production deployment. Credentials remain in .env and the database is only reachable from the Compose network.

## Planned next phases
- Phase 1 (implemented): structured intent classification, simulated read-only business tools, and fixture evaluation.
- Phase 2 (implemented): orchestrated workflows and durable execution records.
- Phase 3 (implemented): explicit local review, simulated action audit and background jobs; real integrations remain out of scope.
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

## Phase 3 — asynchronous job and review state machine

```mermaid
flowchart TD
    A[Submit job] --> B[PostgreSQL queued + temporary ticket]
    B --> C[Redis message: UUID only]
    C --> D[Celery atomic claim]
    D --> E[LangGraph triage]
    E -->|Success| F[Pending review]
    E -->|Failure| G[Failed]
    F -->|Human approve| H[Approved: simulated audit action]
    F -->|Human reject| I[Rejected: no action]
    G -->|Manual retry, max three attempts| B
    B -->|Cancel| J[Cancelled]
    D -->|Cancel| J
    J -->|Manual retry| B
```

PostgreSQL is the authoritative job/result/event store. Each transition and event commit atomically. Approval uses a conditional UPDATE from pending_review; reviewed recommendation is a fixed database record only, not a remote tool call. Duplicate messages cannot claim a job twice, and duplicate reviews return conflict. Retry generates a new UUID and links to the failed/cancelled parent (one successor, three total attempts). Temporary input is cleared on successful triage, failure or cancellation; database backups/WAL may still contain previous data. Never send real personal information. Worker and synchronous playground have distinct process-local concurrency, so don't submit both simultaneously. Redis has no published port. The local API has no identity verification; review indicates local operator interaction, not authenticated actor identity.
