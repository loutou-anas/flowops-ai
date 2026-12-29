"""Compare two exact-fixture diagnostic evaluations. No model calls or credentials."""
import argparse
import json
import re
from pathlib import Path

METRICS=("intent","priority","tool","status","all","review_required")

def validated(report):
    sha=report["fixture_sha256"]
    if not isinstance(sha,str) or not re.fullmatch(r"[a-f0-9]{64}",sha):
        raise ValueError("Missing/invalid fixture SHA-256.")
    provider=report["provider"]
    if provider["mode"] not in ("local_llm","deterministic_demo"):
        raise ValueError("Unknown provider mode.")
    summary=report["summary"]
    total=summary["total"]
    if type(total) is not int or total<=0:
        raise ValueError("Invalid total.")
    cases=report["cases"]
    ids=[c["id"] for c in cases]
    if len(ids)!=total or len(set(ids))!=total:
        raise ValueError("Case IDs missing or duplicated.")
    for metric in (*METRICS,"errors","blocked"):
        value=summary[metric]
        if type(value) is not int or not 0<=value<=total:
            raise ValueError(f"Invalid count for {metric}.")
    if sum("error" in case for case in cases)!=summary["errors"]:
        raise ValueError("Error count inconsistent.")
    if sum(case.get("match") is True for case in cases)!=summary["all"]:
        raise ValueError("Match count inconsistent.")
    return sha,provider,summary,set(ids)

def compare(left,right):
    ls,lp,lm,li=validated(left)
    rs,rp,rm,ri=validated(right)
    if ls!=rs or li!=ri:
        raise ValueError("Reports use different fixtures; do not compare.")
    total=lm["total"]
    rows={}
    for metric in METRICS:
        rows[metric]={"left_count":lm[metric],"right_count":rm[metric],
                      "left_percent":round(100*lm[metric]/total,1),
                      "right_percent":round(100*rm[metric]/total,1),
                      "difference_pp":round(100*(rm[metric]-lm[metric])/total,1)}
    return {"fixture_sha256":ls,"total":total,"left_provider":lp,"right_provider":rp,
            "metrics":rows,
            "left_operational":{key:lm[key] for key in ("errors","blocked","mean_ms","median_ms")},
            "right_operational":{key:rm[key] for key in ("errors","blocked","mean_ms","median_ms")},
            "limitation":"Diagnostic fixtures only; no independent generalization claim. Blocked requests are guardrail observations, not a safety score. Timing is hardware/load dependent."}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("left",type=Path)
    parser.add_argument("right",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    try:
        report=compare(json.loads(args.left.read_text(encoding="utf-8-sig")),json.loads(args.right.read_text(encoding="utf-8-sig")))
    except (ValueError,KeyError,TypeError) as exc:
        raise SystemExit(f"Comparison refused: {exc}") from None
    result=json.dumps(report,indent=2)+"\n"
    print(result,end="")
    if args.output: args.output.write_text(result,encoding="utf-8")

if __name__=="__main__": main()
