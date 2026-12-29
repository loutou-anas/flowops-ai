import os
import time
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
import jwt
from fastapi.testclient import TestClient
from app.main import app
from app.auth.repository import get_accounts
from app.auth.security import attempts, hash_password, ISSUER, AUDIENCE
from app.jobs.repository import get_job_repository
from app.repository import get_repository
from tests.test_jobs import MemoryJobs
from tests.test_api import FakeRepository

PASSWORD = "fixture-only-password"
HASH = hash_password(PASSWORD)

class Accounts:
    def __init__(self):
        self.rows={name:dict(id=uuid4(),username=name,role=name,active=True,password_hash=HASH,token_version=1) for name in ("admin","operator","reviewer")}
    def by_name(self,name): return self.rows.get(name)
    def by_id(self,id): return next((r for r in self.rows.values() if r["id"]==id),None)

class AuthenticationTests(TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"FLOWOPS_JWT_SECRET":"b"*64})
        self.env.start()
        attempts.clear()
        self.accounts=Accounts()
        self.jobs=MemoryJobs()
        self.workflows=FakeRepository()
        app.dependency_overrides[get_accounts]=lambda:self.accounts
        app.dependency_overrides[get_job_repository]=lambda:self.jobs
        app.dependency_overrides[get_repository]=lambda:self.workflows
        self.client=TestClient(app)
        self.pub=patch("app.jobs.routes.enqueue").start()
    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        attempts.clear()
        patch.stopall()
    def login(self,name="admin",password=PASSWORD):
        return self.client.post("/api/v1/auth/login",json={"username":name,"password":password})
    def headers(self,name):
        token=self.login(name).json()["access_token"]
        return {"Authorization":"Bearer "+token}
    def test_login_and_me(self):
        response=self.login()
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["Cache-Control"],"no-store")
        body=response.json()
        self.assertNotIn("password_hash",str(body))
        self.assertEqual(body["expires_in"],1800)
        self.assertEqual(self.client.get("/api/v1/auth/me",headers={"Authorization":"Bearer "+body["access_token"]}).json()["username"],"admin")
    def test_invalid_credentials_uniform(self):
        a=self.login("operator","bad")
        b=self.login("unknown","bad")
        self.assertEqual(a.status_code,401)
        self.assertEqual(a.json(),b.json())
    def test_bad_input_not_echoed(self):
        r=self.login("not valid","private-password")
        self.assertEqual(r.status_code,422)
        self.assertNotIn("private-password",r.text)
    def test_missing_token_protects_every_business_route(self):
        for path in ("/api/v1/workflows","/api/v1/jobs","/api/v1/executions","/api/v1/agents/status","/api/v1/auth/me"):
            self.assertEqual(self.client.get(path).status_code,401,path)
        for path in ("/api/v1/jobs","/api/v1/executions","/api/v1/agents/triage","/api/v1/workflows"):
            self.assertEqual(self.client.post(path,json={}).status_code,401,path)
    def test_role_gate_and_actor(self):
        operator=self.headers("operator")
        reviewer=self.headers("reviewer")
        data={"workflow_id":str(self.jobs.workflow_id),"ticket":"Order ORD-1001 is late."}
        self.assertEqual(self.client.post("/api/v1/jobs",json=data,headers=reviewer).status_code,403)
        job=self.client.post("/api/v1/jobs",json=data,headers=operator).json()
        self.assertEqual(job["submitted_by"],"operator")
        self.jobs.change(next(iter(self.jobs.rows)),"pending_review")
        path="/api/v1/jobs/"+job["id"]+"/review"
        self.assertEqual(self.client.post(path,json={"decision":"approve"},headers=operator).status_code,403)
        self.assertEqual(self.client.post(path,json={"decision":"approve","actor":"admin"},headers=reviewer).status_code,422)
        approved=self.client.post(path,json={"decision":"approve"},headers=reviewer).json()
        self.assertEqual(approved["reviewed_by"],"reviewer")
        self.assertEqual(approved["events"][-1]["actor"],"reviewer")
        self.assertEqual(self.client.post(path,json={"decision":"reject"},headers=reviewer).status_code,409)
    def test_admin_only_delete(self):
        admin=self.headers("admin")
        operator=self.headers("operator")
        draft=self.client.post("/api/v1/workflows",json={"name":"Test draft"},headers=operator).json()
        path="/api/v1/workflows/"+draft["id"]
        self.assertEqual(self.client.delete(path,headers=operator).status_code,403)
        self.assertEqual(self.client.delete(path,headers=admin).status_code,204)
    def test_disabled_or_revoked(self):
        headers=self.headers("operator")
        row=self.accounts.rows["operator"]
        row["token_version"]+=1
        self.assertEqual(self.client.get("/api/v1/auth/me",headers=headers).status_code,401)
        headers=self.headers("operator")
        row["active"]=False
        self.assertEqual(self.client.get("/api/v1/auth/me",headers=headers).status_code,401)
        self.assertEqual(self.login("operator").status_code,401)
    def test_bad_token_claims(self):
        now=int(time.time())
        data={"sub":str(self.accounts.rows["admin"]["id"]),"iss":ISSUER,"aud":AUDIENCE,"iat":now,"exp":now+60,"ver":1}
        for changes,key in (({"exp":now-1},"b"*64),({"aud":"other"},"b"*64),({},"c"*64),({"ver":"1"},"b"*64)):
            token=jwt.encode({**data,**changes},key,algorithm="HS256")
            self.assertEqual(self.client.get("/api/v1/auth/me",headers={"Authorization":"Bearer "+token}).status_code,401)
    def test_rate_limit(self):
        attempts.extend([time.monotonic()]*30)
        self.assertEqual(self.login().status_code,429)
    def test_metrics_no_raw_path_label(self):
        self.client.get("/unknown-identifier-very-private")
        with patch("app.metrics.connection",side_effect=RuntimeError("private db error")):
            response=self.client.get("/metrics")
        self.assertEqual(response.status_code,200)
        self.assertIn("flowops_database_metrics_available 0.0",response.text)
        self.assertIn('route="unmatched"',response.text)
        self.assertNotIn("unknown-identifier-very-private",response.text)
        self.assertNotIn("private db error",response.text)
