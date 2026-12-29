"""Run inside API container. Uses real HTTP, PostgreSQL, Redis and worker."""
import argparse
import json
import secrets
import time
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError
from uuid import uuid4
from app.auth.repository import AccountRepository
from app.auth.security import hash_password
from app.db import connection

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def run(base):
    if base not in {"http://frontend:5173","http://api:8000","http://127.0.0.1:8000"}:
        raise SystemExit("Use an internal local service URL.")
    opener=build_opener(ProxyHandler({}),NoRedirect())
    def call(path,method="GET",body=None,token=None,expect=200,timeout=150):
        headers={"Content-Type":"application/json"}
        if token: headers["Authorization"]="Bearer "+token
        req=Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
        try:
            with opener.open(req,timeout=timeout) as response:
                assert response.status==expect,(path,response.status,expect)
                return None if expect==204 else json.load(response)
        except HTTPError as error:
            assert error.code==expect,(path,error.code,expect)
            return json.load(error)
    repo=AccountRepository()
    users=[]
    tokens={}
    names={}
    jobs=[]
    workflow=None
    marker=uuid4().hex[:10]
    try:
        assert call("/health")["version"]=="0.6.0"
        assert call("/ready")["status"]=="ready"
        call("/api/v1/jobs",expect=401)
        for role in ("admin","operator","reviewer"):
            name=f"smoke-{role}-{marker}"
            password=secrets.token_urlsafe(24)
            account=repo.create(name,role,hash_password(password))
            assert account
            users.append(account["id"])
            names[role]=name
            token=call("/api/v1/auth/login","POST",{"username":name,"password":password})["access_token"]
            tokens[role]=token
            assert call("/api/v1/auth/me",token=token)["role"]==role
        admin,operator,reviewer=(tokens[k] for k in ("admin","operator","reviewer"))
        print("Passed: liveness, readiness, authentication and role identity.")
        call("/api/v1/workflows","POST",{"name":"Forbidden draft"},reviewer,403)
        workflow=call("/api/v1/workflows","POST",{"name":"FlowOps smoke "+marker},operator,201)
        assert any(w["id"]==workflow["id"] for w in call("/api/v1/workflows",token=reviewer)["items"])
        call("/api/v1/workflows/"+workflow["id"],"DELETE",token=operator,expect=403)
        status=call("/api/v1/agents/status",token=operator)
        assert status["available"],"Configured model is not available."
        ticket="My order ORD-1001 has not arrived. Can you check the delivery?"
        body={"workflow_id":workflow["id"],"ticket":ticket}
        call("/api/v1/jobs","POST",body,reviewer,403)
        call("/api/v1/agents/triage","POST",{"ticket":ticket},reviewer,403)
        if status["mode"]=="deterministic_demo":
            result=call("/api/v1/agents/triage","POST",{"ticket":ticket},operator)
            assert result["tool"]["status"]=="ok"
            execution=call("/api/v1/executions","POST",body,operator,201)
            assert execution["status"]=="completed"
            assert call("/api/v1/executions/"+execution["id"],token=reviewer)==execution
        for decision in ("approve","reject"):
            row=call("/api/v1/jobs","POST",body,operator,201)
            jobs.append(row["id"])
            path="/api/v1/jobs/"+row["id"]
            assert row["submitted_by"]==names["operator"]
            deadline=time.monotonic()+180
            while row["status"] in ("queued","running") and time.monotonic()<deadline:
                time.sleep(1)
                row=call(path,token=reviewer)
            assert row["status"]=="pending_review",(row["status"],row["error"])
            assert row["result"]["requires_human_review"] is True
            assert row["simulated_action"] is None and "ticket" not in row
            call(path+"/review","POST",{"decision":decision},operator,403)
            call(path+"/review","POST",{"decision":decision,"actor":"admin"},reviewer,422)
            row=call(path+"/review","POST",{"decision":decision},reviewer)
            expected="approved" if decision=="approve" else "rejected"
            assert row["status"]==expected and row["reviewed_by"]==names["reviewer"]
            assert row["simulated_action"]==("record_reviewed_recommendation" if decision=="approve" else None)
            assert row["events"][0]["actor"]==names["operator"]
            assert row["events"][-1]["actor"]==names["reviewer"]
            call(path+"/review","POST",{"decision":decision},reviewer,409)
            print(f"Passed: {expected}, verified reviewer, duplicate and unauthorized review denied.")
        with connection() as conn:
            count=conn.execute("SELECT count(*) AS n FROM jobs WHERE id=ANY(%s::uuid[]) AND ticket IS NOT NULL",(jobs,)).fetchone()["n"]
            assert count==0
        with opener.open("http://127.0.0.1:8000/metrics",timeout=10) as response:
            metrics=response.read().decode()
            assert "flowops_database_metrics_available 1.0" in metrics
            assert "flowops_jobs" in metrics and "flowops_http_requests_total" in metrics
            assert not any(name in metrics for name in names.values())
        print("Passed: temporary tickets cleared; aggregate metrics available.")
    finally:
        try:
            if workflow:
                for job in jobs:
                    path="/api/v1/jobs/"+job
                    if call(path,token=tokens["admin"])["status"] in ("queued","running"):
                        call(path+"/cancel","POST",token=tokens["admin"])
                call("/api/v1/workflows/"+workflow["id"],"DELETE",token=tokens["admin"],expect=204)
        finally:
            for account_id in users:
                repo.disable(account_id)
    if tokens:
        call("/api/v1/auth/me",token=tokens["admin"],expect=401)
    print("Authenticated integration passed. Labeled smoke audit rows retained; test accounts disabled.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--base",default="http://frontend:5173")
    run(parser.parse_args().base.rstrip("/"))
