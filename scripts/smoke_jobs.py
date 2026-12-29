"""Actual broker, worker, DB and review integration via HTTP. Retains labeled audit jobs."""
import argparse
import os
import json
import time
from urllib.error import HTTPError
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
        req=Request(base+path,data=json.dumps(body).encode() if body is not None else None,
                    method=method,headers={"Content-Type":"application/json", "Authorization":"Bearer "+token})
        try:
            with urlopen(req,timeout=15) as response:
                assert response.status==expect,(response.status,expect)
                return None if expect==204 else json.load(response)
        except HTTPError as exc:
            if exc.code==expect:
                return json.load(exc)
            raise
    name="Job smoke "+str(uuid4())[:8]
    workflow=call("/api/v1/workflows","POST",{"name":name,"description":"Temporary integration test"},201)
    ids=[]
    try:
        for decision in ("approve","reject"):
            row=call("/api/v1/jobs","POST",{"workflow_id":workflow["id"],"ticket":"My order ORD-1001 has not arrived."},201)
            ids.append(row["id"])
            path="/api/v1/jobs/"+row["id"]
            # A fast deterministic worker may already have finished by the initial response.
            deadline=time.monotonic()+180
            while row["status"] in ("queued","running") and time.monotonic()<deadline:
                time.sleep(1)
                row=call(path)
            assert row["status"]=="pending_review",f"Job did not reach review: {row['status']} {row['error']}"
            assert row["simulated_action"] is None
            assert row["result"]["requires_human_review"] is True
            assert row["trace"] and row["trace"][0]["node"]=="intake"
            assert "ticket" not in row
            reviewed=call(path+"/review","POST",{"decision":decision})
            expected="approved" if decision=="approve" else "rejected"
            assert reviewed["status"]==expected
            assert reviewed["simulated_action"]==("record_reviewed_recommendation" if decision=="approve" else None)
            assert [e["status"] for e in reviewed["events"]]==["queued","running","pending_review",expected]
            call(path+"/review","POST",{"decision":decision},409)
            assert call(path)==reviewed
            print(f"Passed: worker and queue -> pending review -> {expected}; duplicate review rejected.")
    finally:
        for job_id in ids:
            path="/api/v1/jobs/"+job_id
            try:
                if call(path)["status"] in ("queued","running"):
                    call(path+"/cancel","POST")
            except Exception:
                print("Inspect test job history; cleanup could not be completed.")
        call("/api/v1/workflows/"+workflow["id"],"DELETE",expect=204)
    for job_id in ids:
        row=call("/api/v1/jobs/"+job_id)
        assert row["workflow_id"] is None and row["workflow_name"]==name
    assert call("/api/v1/jobs")["total"]>=2
    print("Passed: review audit retained after temporary draft deletion. Two labeled job records retained.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",default="http://127.0.0.1:5175")
    run(parser.parse_args().base.rstrip("/"))
