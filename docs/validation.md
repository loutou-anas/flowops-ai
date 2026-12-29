# Phase 0 validation

Verified in the authoring workspace:
- Python 3.12: 8/8 unit tests passed in a clean virtual environment installed from the declared dependency set.
- Node 24: npm ci succeeded using the included package lock.
- Vitest: 4/4 frontend API tests passed.
- TypeScript check and Vite production build succeeded.
- Compose and GitHub Actions files parsed as YAML.
- Python modules compiled successfully.

Not yet verified: actual Docker images/containers, PostgreSQL migration and query execution, Windows PowerShell scripts, real proxy integration, browser interaction, and GitHub Actions runs. Docker/PostgreSQL were not installed in the authoring environment. Run scripts/smoke_local.ps1 on the target Windows laptop before tagging v0.1.0. The HTTPX test client emits a deprecation warning for Starlette; tests still pass. No LLM integration exists in Phase 0.


## Phase 1 authoring validation (v0.2.0)

- 21 backend unit tests passed (including mocked Ollama response contract and error cases).
- 7 frontend unit tests passed; TypeScript/Vite build succeeded.
- 7/7 deterministic fixture decisions matched the expected labels and tool outcomes in the API.
- Phase 0 database migration unchanged; upgrade archive contains source files only.

These are software and deterministic fixture checks, not independent LLM performance evidence. The authoring environment has no Docker or Ollama service, so the Compose overlay, actual local inference, PostgreSQL regression smoke test, and Windows commands must be validated on the target laptop. The Phase 0 HTTPX deprecation warning remains.

## Phase 2 expectations

- 31 backend tests covering previous behavior, LangGraph tool/skip/blocked paths, failed execution records, invalid requests, shared semaphore and schema history.
- 10 frontend API client tests, TypeScript and Vite build.
- Demo smoke test through real PostgreSQL: run, inspect, list, delete temporary draft, confirm execution survives with null workflow ID.
- Local Ollama smoke: existing provider availability, workflow CRUD and execution list; run the fictional order ticket in the execution studio and refresh.
- After upgrading a Phase 1 instance, confirm previously existing drafts remain and schema versions 1 and 2 exist.
- Evidence and node logs are bounded; raw ticket text is intentionally not stored as a separate field. Fictional order references can appear in results.
- Test reports do not establish real-world model accuracy or production readiness.

## Phase 3 expectations

- 41 backend unit/contract tests; 14 frontend API tests; TypeScript/Vite build.
- Actual queue and worker smoke: two labeled jobs, pending_review before any simulated action, one approve, one reject, duplicate review returns 409, audit persists following draft deletion.
- Unit tests cover duplicate deliveries, failed model/queue, cancellation during inference, bounded retry chain, input validation and state conflicts.
- Check schema migration 3 preserves the prior workflow and execution rows. Inspect worker logs and Redis ping.
- Use fictional data only; local review is not authenticated. A process/broker/DB interruption can leave queued/running job; cancel and explicitly retry. Do not claim exactly-once execution or automatic crash recovery.


## Phase 4 authoring verification

- 52 backend unit/contract tests passed, including 31 deterministic fixture scenarios in a parameterized test, role denial, token validation/revocation, actor attribution, rate limit and metric label privacy.
- 17 frontend API tests and TypeScript/Vite production build passed.
- PostgreSQL-compatible PGlite SQL integration passed: migrate populated schema v3 to v4; preserve legacy actor nulls; create/reset/disable accounts; submit, claim, approve/reject, cancel/retry; actor attribution and aggregate metrics.
- YAML and dashboard JSON parse; ZIP overlay includes only modified/new project files.
- Docker Desktop, Redis/Celery integration with real Ollama, actual PostgreSQL container, Grafana/Prometheus image startup, PowerShell scripts and GitHub Actions still need local verification. No real LLM score claimed for the expanded suite.

## Phase 5 release candidate authoring verification

- 52 backend unit/contract tests, 17 frontend unit tests, and 4 evaluation comparison unit tests.
- Frontend TypeScript and Vite build passed.
- Phase 5 changes the runtime packaging, not the graph or fixture labels.
- Existing Phase 4 local report: 19/31 complete fixture matches, 0 runtime errors, 31/31 review-required, 7 blocked tool requests, mean latency 2978.7 ms.
- Docker, NGINX container startup, actual PostgreSQL/Redis/Celery integration, live monitoring and Windows PowerShell acceptance are pending on the target laptop. The phase5.md procedure covers these checks.
- No new model score, security certification, Internet-facing deployment or production readiness claim.
