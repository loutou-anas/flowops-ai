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
