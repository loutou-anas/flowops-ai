# Phase 4 - Local validation results

Date: 2026-12-29
Version: v0.5.0
Provider: Ollama
Model: Qwen2.5:1.5B
Inference: CPU

## Software validation

- Backend tests: 52/52 passed
- Frontend tests: 17/17 passed
- Frontend production build: passed
- Authentication and RBAC: passed
- Authenticated approval audit: passed
- Unauthorized approval prevention: passed
- Prometheus integration: passed
- Grafana dashboard: operational

## LLM diagnostic evaluation

- Total scenarios: 31
- Intent classification: 26/31 (83.9%)
- Priority classification: 25/31 (80.6%)
- Tool selection: 27/31 (87.1%)
- Tool outcome: 24/31 (77.4%)
- Complete scenario match: 19/31 (61.3%)
- Runtime errors: 0
- Blocked tool requests: 7
- Human review required: 31/31
- Mean latency: 2978.7 ms
- Median latency: 2890 ms

## Limitations

These predefined diagnostic fixtures do not establish
real-world generalization or production readiness.
Classification and prompt-injection robustness require
further evaluation.

All business actions remain simulations.
