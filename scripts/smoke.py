"""Real API/database round trip via the frontend proxy; removes its test record."""
import argparse
import json
from urllib.request import Request, urlopen
from uuid import uuid4


def run(base):
    def call(path, method="GET", body=None, expect=200):
        payload = json.dumps(body).encode() if body is not None else None
        req = Request(base + path, data=payload, method=method, headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=12) as response:
            assert response.status == expect, response.status
            return json.load(response) if expect != 204 else None

    with urlopen(base + "/", timeout=12) as response:
        assert response.status == 200 and "FlowOps AI" in response.read().decode()
    assert call("/health")["status"] == "ok"
    assert call("/ready")["status"] == "ready"
    marker = "Smoke test " + str(uuid4())[:8]
    row = call("/api/v1/workflows", "POST", {"name": marker, "description": "Temporary test"}, 201)
    try:
        page = call("/api/v1/workflows?limit=20&offset=0")
        assert any(item["id"] == row["id"] and item["status"] == "draft" for item in page["items"])
    finally:
        call("/api/v1/workflows/" + row["id"], "DELETE", expect=204)
    print("Passed: frontend proxy, liveness, readiness, database create/list/delete.")
    agent = call("/api/v1/agents/status")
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
