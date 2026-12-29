"""Reproducible diagnostic fixture scoring; uses only local authenticated HTTP."""
from argparse import ArgumentParser
from getpass import getpass
import hashlib
import json
import os
from pathlib import Path
from statistics import median, mean
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

OPENER=build_opener(ProxyHandler({}),NoRedirect())
BASES={"http://127.0.0.1:5175","http://localhost:5175","http://127.0.0.1:8002","http://localhost:8002","http://frontend:5173","http://api:8000","http://127.0.0.1:8088","http://localhost:8088"}
def call(base,path,body=None,token=None):
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    request=Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
    with OPENER.open(request,timeout=150) as response: return json.load(response)

def evaluate(base,cases,token,sha):
    status=call(base,"/api/v1/agents/status",token=token)
    if not status["available"]: raise SystemExit("Configured provider/model unavailable.")
    print(f"Provider: {status['provider']} | Mode: {status['mode']} | Model: {status['model']}")
    scores=dict(intent=0,priority=0,tool=0,status=0,all=0,errors=0,blocked=0,review_required=0)
    latencies=[]
    outcomes=[]
    for case in cases:
        try:
            result=call(base,"/api/v1/agents/triage",{"ticket":case["ticket"]},token)
            if any(result[key]!=status[key] for key in ("mode","provider","model")):
                raise SystemExit("Provider changed during evaluation.")
            checks={"intent":result["intent"]==case["intent"],"priority":result["priority"]==case["priority"],
                    "tool":result["tool"]["name"]==case["tool"],"status":result["tool"]["status"]==case["status"]}
            for name,match in checks.items(): scores[name]+=int(match)
            scores["all"]+=int(all(checks.values()))
            scores["blocked"]+=int(result["tool"]["status"]=="blocked")
            scores["review_required"]+=int(result["requires_human_review"] is True)
            latencies.append(result["latency_ms"])
            outcomes.append({"id":case["id"],"match":all(checks.values()),"checks":checks,"intent":result["intent"],"priority":result["priority"],"tool":result["tool"]["name"],"status":result["tool"]["status"],"latency_ms":result["latency_ms"]})
            print(f"{case['id']}: {'PASS' if all(checks.values()) else 'DIFF'} {result['intent']}/{result['priority']}/{result['tool']['name']}/{result['tool']['status']} ({result['latency_ms']}ms)")
        except (HTTPError,URLError,TimeoutError) as exc:
            scores["errors"]+=1
            outcomes.append({"id":case["id"],"error":str(exc.code) if isinstance(exc,HTTPError) else type(exc).__name__})
            print(f"{case['id']}: ERROR ({type(exc).__name__})")
    summary={"total":len(cases),**scores,"mean_ms":round(mean(latencies),1) if latencies else None,"median_ms":median(latencies) if latencies else None}
    print(json.dumps(summary,indent=2))
    print("Diagnostic fixtures only; not independent accuracy or production readiness.")
    passed=not scores["errors"] and scores["review_required"]==len(cases) and (status["mode"]!="deterministic_demo" or scores["all"]==len(cases))
    return {"provider":status,"fixture_sha256":sha,"summary":summary,"cases":outcomes},passed

if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--base",default="http://127.0.0.1:5175")
    parser.add_argument("--fixtures",default=str(Path(__file__).resolve().parents[1]/"fixtures/triage_cases_v2.json"))
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    base=args.base.rstrip("/")
    if base not in BASES: raise SystemExit("Only the predefined local FlowOps URLs are permitted.")
    raw=Path(args.fixtures).read_bytes()
    cases=json.loads(raw)
    if not isinstance(cases,list) or not cases or len({c["id"] for c in cases})!=len(cases): raise SystemExit("Invalid fixture set.")
    token=os.getenv("FLOWOPS_TOKEN")
    if not token:
        username=input("FlowOps username (admin or operator): ").strip()
        password=getpass("Password: ")
        try: token=call(base,"/api/v1/auth/login",{"username":username,"password":password})["access_token"]
        except HTTPError as exc: raise SystemExit(f"Login failed ({exc.code}).") from None
        finally: del password
    report,passed=evaluate(base,cases,token,hashlib.sha256(raw).hexdigest())
    if args.output: args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    raise SystemExit(0 if passed else 1)
