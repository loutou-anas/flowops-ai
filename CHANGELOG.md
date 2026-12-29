# Changelog

## v0.6.0 — Phase 5 (release candidate)
- Compiled React frontend served by non-root NGINX; internal-only FastAPI port.
- Dedicated runtime-only API and worker image; read-only application root filesystems.
- Same-origin allowlisted proxy, static cache rules, security headers and request limit.
- Release acceptance scripts and deterministic CI deployment checks.
- Browser autofill-compatible sign-in form.
- Exact-fixture diagnostic comparison tool and unit tests.
- Optional release port/model settings; prior accounts and schema versions 1–4 unchanged.

## v0.5.0 — Phase 4
- Local JWT authentication, role authorization and attributable job review audit.
- Prometheus metrics, Grafana dashboard and expanded 31-case local LLM diagnostics.

## v0.4.0 — Phase 3
- Redis/Celery background jobs, explicit human review, simulated action audit.
- Job history, cancellation and bounded manual retry.

## v0.3.0 — Phase 2
- LangGraph orchestration and persistent execution history.

## v0.2.0 — Phase 1
- Optional Ollama local LLM, deterministic demo provider, restricted read-only tools and diagnostics.

## v0.1.0 — Phase 0
- Docker Compose foundation, FastAPI workflow registry, PostgreSQL, React studio and smoke tests.
