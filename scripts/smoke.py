"""Real API/database round trip via the proxy; retains a labeled demo execution audit record."""
import argparse
import os
import json
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from uuid import uuid4


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

urlopen=build_opener(ProxyHandler({}),NoRedirect()).open

def run(base):
    token=os.getenv("FLOWOPS_TOKEN")
    if not token: raise SystemExit("Use smoke_phase4.py or provide a local admin FLOWOPS_TOKEN.")
    if base not in {"http://127.0.0.1:5175","http://localhost:5175","http://frontend:5173"}: raise SystemExit("Local URLs only.")
    def call(path, method="GET", body=None, expect=200):
        payload = json.dumps(body).encode() if body is not None else None
        req = Request(base + path, data=payload, method=method, headers={"Content-Type": "application/json", "Authorization":"Bearer "+token})
        with urlopen(req, timeout=12) as response:
            assert response.status == expect, response.status
            return json.load(response) if expect != 204 else None

    with urlopen(base + "/", timeout=12) as response:
        assert response.status == 200 and "FlowOps AI" in response.read().decode()
    assert call("/health")["status"] == "ok"
    assert call("/ready")["status"] == "ready"
    agent = call("/api/v1/agents/status")
    execution_id = None
    marker = "Smoke test " + str(uuid4())[:8]
    row = call("/api/v1/workflows", "POST", {"name": marker, "description": "Temporary test"}, 201)
    try:
        page = call("/api/v1/workflows?limit=20&offset=0")
        assert any(item["id"] == row["id"] and item["status"] == "draft" for item in page["items"])
        assert isinstance(call("/api/v1/executions?limit=10&offset=0")["items"], list)
        if agent["mode"] == "deterministic_demo":
            execution = call("/api/v1/executions", "POST", {
                "workflow_id": row["id"], "ticket": "My order ORD-1001 has not arrived."
            }, 201)
            execution_id = execution["id"]
            assert execution["status"] == "completed"
            assert execution["result"]["tool"]["status"] == "ok"
            assert execution["result"]["requires_human_review"] is True
            assert [step["node"] for step in execution["trace"]] == ["intake", "classify", "authorize", "tool", "recommend"]
            assert "ticket" not in execution
            assert call("/api/v1/executions/" + execution_id) == execution
            assert any(item["id"] == execution_id for item in call("/api/v1/executions")["items"])
    finally:
        call("/api/v1/workflows/" + row["id"], "DELETE", expect=204)
    print("Passed: frontend proxy, liveness, readiness, database create/list/delete.")
    if execution_id:
        persisted = call("/api/v1/executions/" + execution_id)
        assert persisted["workflow_id"] is None and persisted["workflow_name"] == marker
        print("Passed: LangGraph execution, trace, PostgreSQL history, retained audit after draft deletion.")
    else:
        print("Passed: execution history API. Run a real local LLM execution manually.")
    if agent["mode"] == "deterministic_demo":
        assert agent["available"] is True
        result = call("/api/v1/agents/triage", "POST", {"ticket": "My order ORD-1001 has not arrived."})
        assert result["mode"] == "deterministic_demo" and result["intent"] == "delivery_issue"
        assert result["tool"]["status"] == "ok" and result["requires_human_review"] is True
        print("Passed: deterministic agent, read-only demo tool, review gate.")
    else:
        print("Local LLM configured; run the separate fixture evaluation after pulling the model.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:5175")
    run(parser.parse_args().base.rstrip("/"))
