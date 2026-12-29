# Phase 1 — Support triage agent (v0.2.0)

## Apply the upgrade

First verify a clean v0.1.0 commit and tag. Extract the Phase 1 overlay at the project root. It changes only source/documentation files, not .env, database schema, or data. Do not delete named volumes.

```powershell
Set-Location "$HOME\Projects\flowops-ai"
git status --short
Expand-Archive -Path "$HOME\Downloads\FlowOps_AI_Phase_1.zip" -DestinationPath . -Force
docker compose config --quiet
docker compose up -d --build --wait
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke_local.ps1
```

## Default deterministic demo

Open http://127.0.0.1:5175 and select Agent playground. Try the demo ticket "My order ORD-1001 has not arrived yet." The demo provider is a deterministic rule fixture, not a trained AI. It should return delivery_issue / normal, a read-only order lookup, IN_TRANSIT, and a human-review recommendation. It cannot send messages, access payment systems or modify records.

## Optional real local LLM (CPU)

The local Ollama service is opt-in, isolated on the Compose network and has no published host port. Its image/model download can be deferred until a stable internet connection is available.

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml config --quiet
docker compose -f compose.yaml -f compose.ollama.yaml up -d ollama
docker compose -f compose.yaml -f compose.ollama.yaml exec -T ollama ollama pull qwen2.5:1.5b
docker compose -f compose.yaml -f compose.ollama.yaml exec -T ollama ollama list
docker compose -f compose.yaml -f compose.ollama.yaml up -d --build --wait api frontend
```

Refresh the browser and check provider status. The UI must show "Local LLM" and the model ID before any result may be described as an LLM prediction. A missing model returns unavailable; no silent fallback to rules.

Use synthetic tickets only. The local model makes a structured decision using Ollama's /api/chat with JSON schema. Pydantic rejects malformed output. A server-side dispatcher selects at most one approved read-only simulated tool, derives its order reference from the ticket or policy topic from the validated intent, and blocks incompatible requests. Recommendations are deterministic from validated intent and tool evidence, not model-generated prose. A model can still misclassify or choose an allowed but inappropriate tool. All results require human review. No arbitrary code, tool arguments or outbound integration. This is not an operational support service.

Official references:
- https://docs.ollama.com/capabilities/structured-outputs
- https://docs.ollama.com/docker
- https://ollama.com/library/qwen2.5

## Fixture evaluation

From the project root, if host Python is installed:
```powershell
python scripts/evaluate_agent.py
```

Without host Python, copy the test files into the running API container's temporary directory and use container Python:
```powershell
docker compose cp .\fixtures\triage_cases.json api:/tmp/flowops_triage_cases.json
docker compose cp .\scripts\evaluate_agent.py api:/tmp/flowops_evaluate_agent.py
docker compose exec -T api python /tmp/flowops_evaluate_agent.py --base http://frontend:5173 --fixtures /tmp/flowops_triage_cases.json
```

The seven known fixtures diagnose intent, priority, tool and outcome consistency. They are not independent benchmark evidence. Real LLM results may differ from the expected labels; report errors honestly. There is no required accuracy gate on this tiny local model. The app does not store ticket text or agent executions.

## Switch back to demo

```powershell
docker compose -f compose.yaml -f compose.ollama.yaml stop ollama
docker compose up -d --force-recreate --wait api frontend
```

The model volume and workflow database remain intact. No new SQL migration. Do not use `docker compose down -v`.

## Constraints

Loopback developer application, no login or tenancy, no real business integrations, no production exposure, no independent model performance claim. One simultaneous triage request per API process. Model payloads capped at 64 KiB, ticket capped at 2,000 characters, restricted fixed network endpoint; socket timeout is not a hard end-to-end execution deadline. Ollama optional image and model tags are mutable; record their digests for future reproducible experiments. Real LLM provider not verified in authoring environment.
