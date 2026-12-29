# Architecture (v0.6.0)

Browser -> React/Vite (127.0.0.1:5175) -> same-origin Vite proxy -> FastAPI (127.0.0.1:8002) -> PostgreSQL (private Docker network).

The user can create, list and delete workflow definitions. Workflow definitions remain drafts and may be selected as the named context for a fixed graph execution. PostgreSQL stores UUIDs, names, descriptions, status and creation timestamps. Pagination bounds list responses. SQL parameter binding prevents SQL injection in queries. A transactional versioned schema migration runs before the API starts. Liveness does not need the database; readiness does.

No public network exposure or external tool execution. Phase 4 adds local account authentication. Redis and Celery serve the separate background job path. The agent playground has a deterministic demo mode and an opt-in private local Ollama service. The developer server is not a production deployment. Credentials remain in .env and the database is only reachable from the Compose network.

## Planned next phases
- Phase 1 (implemented): structured intent classification, simulated read-only business tools, and fixture evaluation.
- Phase 2 (implemented): orchestrated workflows and durable execution records.
- Phase 3 (implemented): explicit local review, simulated action audit and background jobs; real integrations remain out of scope.
- Phase 4 (implemented): local role authorization, actor audit, aggregate observability and expanded fixture diagnostics.
- Phase 5: production-style local deployment; actual cloud hosting remains future work.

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

PostgreSQL is the authoritative job/result/event store. Each transition and event commit atomically. Approval uses a conditional UPDATE from pending_review; reviewed recommendation is a fixed database record only, not a remote tool call. Duplicate messages cannot claim a job twice, and duplicate reviews return conflict. Retry generates a new UUID and links to the failed/cancelled parent (one successor, three total attempts). Temporary input is cleared on successful triage, failure or cancellation; database backups/WAL may still contain previous data. Never send real personal information. Worker and synchronous playground have distinct process-local concurrency, so don't submit both simultaneously. Redis has no published port. Phase 3 review did not identify the actor; those historic records remain unchanged. Phase 4 requires authenticated identities for new job mutations.


## Phase 4 — identity and operations

```mermaid
flowchart LR
    Browser[React login and workflow UI] --> API[FastAPI JWT + role gate]
    API --> DB[(PostgreSQL accounts, jobs, events)]
    API --> Redis[(Redis job UUID)]
    Redis --> Worker[Celery worker]
    Worker --> Graph[LangGraph + local Ollama]
    Graph --> DB
    Reviewer[Authenticated reviewer] --> API
    API --> Metrics[Aggregate metrics endpoint]
    Prometheus --> Metrics
    Grafana --> Prometheus
```

Account passwords are Argon2id hashes; access tokens are signed with an independent generated secret. The API reloads active status, token version and role from PostgreSQL per request. Actor attribution is stored with the transition in one transaction. Worker events have no human actor. Previous rows remain readable with null attribution. UI restriction is supplementary; API roles are authoritative. All roles read the shared local workspace. Prometheus scrapes aggregate API HTTP metrics and PostgreSQL job counts; Grafana provides a separately authenticated dashboard. This is not production multi-user deployment or distributed tracing.


## Phase 5 — release runtime

```mermaid
flowchart LR
    Browser[Browser on localhost:8088] --> NGINX[NGINX: static React + API reverse proxy]
    NGINX --> API[Private FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis)]
    Redis --> Worker[Celery]
    API --> Ollama[Optional Ollama]
    Worker --> Ollama
    Worker --> DB
    Prometheus[Prometheus localhost:9095] --> API
    Grafana[Grafana localhost:3005] --> Prometheus
```

The frontend build uses Node only in its build stage; the runtime serves compiled assets via non-root NGINX. The API and worker use the same runtime-only Python build and private network. All three app containers run non-root with read-only root filesystems, limited writable temporary space and dropped Linux capabilities. Database, Redis and optional model/monitoring volumes are unchanged. The same-origin gateway forwards only /api/v1/, /health and /ready, applies a 64 KiB request limit and browser security headers. Prometheus still reaches internal /metrics. The release is loopback-only, with no TLS, real integrations, cloud deployment or external identity provider. No new migration is introduced. See phase5.md for operations.
