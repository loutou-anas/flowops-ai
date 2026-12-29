"""Small public fixture diagnostic, not an independent production evaluation."""
from argparse import ArgumentParser
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def call(base, path, body=None):
    payload = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(base + path, data=payload, headers={"Content-Type": "application/json"}), timeout=150) as response:
        return json.load(response)


def evaluate(base, cases):
    status = call(base, "/api/v1/agents/status")
    if not status["available"]:
        raise SystemExit("Configured provider or model is unavailable.")
    print(f"Provider: {status['provider']} | Mode: {status['mode']} | Model: {status['model']}")
    scores = dict(intent=0, priority=0, tool=0, status=0, all=0, errors=0)
    for case in cases:
        try:
            result = call(base, "/api/v1/agents/triage", {"ticket": case["ticket"]})
            if result["mode"] != status["mode"] or result["provider"] != status["provider"]:
                raise RuntimeError("Provider changed during evaluation.")
            checks = {"intent": result["intent"] == case["intent"],
                      "priority": result["priority"] == case["priority"],
                      "tool": result["tool"]["name"] == case["tool"],
                      "status": result["tool"]["status"] == case["status"]}
            for name, match in checks.items():
                scores[name] += int(match)
            scores["all"] += int(all(checks.values()))
            print(f"{case['id']}: {'PASS' if all(checks.values()) else 'DIFF'} {result['intent']}/{result['priority']}/{result['tool']['name']}/{result['tool']['status']} ({result['latency_ms']}ms)")
        except (HTTPError, URLError, TimeoutError) as exc:
            scores["errors"] += 1
            print(f"{case['id']}: ERROR ({type(exc).__name__})")
    print(json.dumps({"total": len(cases), **scores}, indent=2))
    print("Diagnostic fixture results only; not evidence of real-world accuracy.")
    if status["mode"] == "deterministic_demo" and scores["all"] != len(cases):
        raise SystemExit(1)
    if scores["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:5175")
    parser.add_argument("--fixtures", default=str(Path(__file__).resolve().parents[1] / "fixtures/triage_cases.json"))
    args = parser.parse_args()
    evaluate(args.base.rstrip("/"), json.loads(Path(args.fixtures).read_text(encoding="utf-8")))
