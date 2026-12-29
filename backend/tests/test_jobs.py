from app.auth.security import current_user
from app.auth.schemas import User
from uuid import UUID
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.agents.providers import DemoProvider, ProviderUnavailable
from app.jobs.repository import get_job_repository
from app.jobs.worker import execute_job, celery_app

class MemoryJobs:
    """API/worker contract double; SQL integration is verified separately by the smoke test."""
    def __init__(self):
        self.workflow_id = uuid4()
        self.rows = {}
        self.tickets = {}
    def _new(self, workflow_id,ticket,attempt=1,retry_of=None,actor=None):
        now=datetime.now(timezone.utc)
        row=dict(id=uuid4(),workflow_id=workflow_id,workflow_name="Support",
                 status="queued",attempt=attempt,retry_of=retry_of,result=None,trace=[],
                 error=None,simulated_action=None,created_at=now,updated_at=now,
                 started_at=None,reviewed_at=None,submitted_by=actor,reviewed_by=None,events=[dict(status="queued",created_at=now,actor=actor)])
        self.rows[row["id"]]=row
        self.tickets[row["id"]]=ticket
        return row
    def create(self,workflow_id,ticket,actor=None):
        return self._new(workflow_id,ticket,actor=actor) if workflow_id==self.workflow_id else None
    def change(self,job_id,status,actor=None,**fields):
        row=self.rows[job_id]
        now=datetime.now(timezone.utc)
        row.update(status=status,updated_at=now,**fields)
        row["events"].append(dict(status=status,created_at=now,actor=actor))
        if status not in {"queued","running"}:
            self.tickets.pop(job_id,None)
        return row
    def claim(self,job_id):
        row=self.rows.get(job_id)
        if not row or row["status"]!="queued": return None
        self.change(job_id,"running",started_at=datetime.now(timezone.utc))
        return {"id":job_id,"ticket":self.tickets[job_id]}
    def finish(self,job_id,trace,result,error):
        if self.rows[job_id]["status"]!="running": return None
        return self.change(job_id,"pending_review" if result else "failed",trace=trace,result=result,error=error)
    def publish_failure(self,job_id):
        if self.rows[job_id]["status"]=="queued":
            self.change(job_id,"failed",error="Queue publication failed.")
    def review(self,job_id,decision,actor=None):
        if not self.rows.get(job_id) or self.rows[job_id]["status"]!="pending_review": return None
        return self.change(job_id,"approved" if decision=="approve" else "rejected",
                           simulated_action="record_reviewed_recommendation" if decision=="approve" else None,
                           reviewed_at=datetime.now(timezone.utc),reviewed_by=actor,actor=actor)
    def cancel(self,job_id,actor=None):
        if not self.rows.get(job_id) or self.rows[job_id]["status"] not in {"queued","running"}: return None
        return self.change(job_id,"cancelled",actor=actor)
    def retry(self,job_id,ticket,actor=None):
        row=self.rows.get(job_id)
        if not row or row["status"] not in {"failed","cancelled"} or row["attempt"]>=3 or any(r["retry_of"]==job_id for r in self.rows.values()):
            return None
        return self._new(row["workflow_id"],ticket,row["attempt"]+1,job_id,actor=actor)
    def list(self,limit,offset):
        return {"items":list(self.rows.values())[offset:offset+limit],"total":len(self.rows),"limit":limit,"offset":offset}
    def get(self,job_id):
        return self.rows.get(job_id)

class JobTests(TestCase):
    def setUp(self):
        self.repo=MemoryJobs()
        app.dependency_overrides[get_job_repository]=lambda:self.repo
        app.dependency_overrides[current_user] = lambda: User(id=UUID(int=1),username="test-admin",role="admin",active=True)
        self.client=TestClient(app)
        self.publish=patch("app.jobs.routes.enqueue").start()
    def tearDown(self):
        self.client.close()
        app.dependency_overrides.pop(current_user,None)
        app.dependency_overrides.pop(get_job_repository,None)
        patch.stopall()
    def submit(self):
        response=self.client.post("/api/v1/jobs",json={"workflow_id":str(self.repo.workflow_id),"ticket":"My order ORD-1001 is late."})
        self.assertEqual(response.status_code,201)
        return response.json()
    def run_worker(self,row,provider_factory=DemoProvider):
        from uuid import UUID
        execute_job(UUID(row["id"]),self.repo,provider_factory)
        return self.client.get("/api/v1/jobs/"+row["id"]).json()
    def review(self,row,decision):
        return self.client.post("/api/v1/jobs/"+row["id"]+"/review",json={"decision":decision})
    def test_submission_publishes_id_only(self):
        row=self.submit()
        self.assertEqual(row["status"],"queued")
        self.publish.assert_called_once()
        self.assertEqual(str(self.publish.call_args.args[0]),row["id"])
        self.assertNotIn("ticket",row)
        self.assertIsNone(row["simulated_action"])
    def test_graph_then_approval(self):
        row=self.submit()
        self.assertEqual(self.review(row,"approve").status_code,409)
        pending=self.run_worker(row)
        self.assertEqual(pending["status"],"pending_review")
        self.assertIsNone(pending["simulated_action"])
        self.assertEqual(pending["result"]["tool"]["status"],"ok")
        approved=self.review(row,"approve").json()
        self.assertEqual(approved["status"],"approved")
        self.assertEqual(approved["simulated_action"],"record_reviewed_recommendation")
        self.assertEqual([e["status"] for e in approved["events"]],["queued","running","pending_review","approved"])
        self.assertEqual(self.review(row,"approve").status_code,409)
        self.assertEqual(self.review(row,"reject").status_code,409)
        self.assertFalse(self.repo.tickets)
    def test_rejection_does_not_record_action(self):
        row=self.submit()
        self.run_worker(row)
        rejected=self.review(row,"reject").json()
        self.assertEqual(rejected["status"],"rejected")
        self.assertIsNone(rejected["simulated_action"])
    def test_duplicate_delivery_does_not_run_model_again(self):
        row=self.submit()
        self.run_worker(row)
        with patch("app.jobs.worker.run_graph") as graph:
            self.run_worker(row)
            graph.assert_not_called()
    def test_failed_provider_retry_has_new_id_and_bounded_chain(self):
        def unavailable(): raise ProviderUnavailable("secret")
        row=self.submit()
        for attempt in (1,2,3):
            failed=self.run_worker(row,unavailable)
            self.assertEqual(failed["status"],"failed")
            self.assertEqual(failed["attempt"],attempt)
            self.assertNotIn("secret",str(failed))
            self.assertFalse(self.repo.tickets)
            retry=self.client.post("/api/v1/jobs/"+row["id"]+"/retry",json={"ticket":"Please review this order."})
            if attempt==3:
                self.assertEqual(retry.status_code,409)
            else:
                self.assertEqual(retry.status_code,201)
                next_row=retry.json()
                self.assertNotEqual(row["id"],next_row["id"])
                self.assertEqual(next_row["retry_of"],row["id"])
                self.assertEqual(self.client.post("/api/v1/jobs/"+row["id"]+"/retry",json={"ticket":"Please review this order."}).status_code,409)
                row=next_row
    def test_cancel_queued_prevents_inference(self):
        row=self.submit()
        response=self.client.post("/api/v1/jobs/"+row["id"]+"/cancel")
        self.assertEqual(response.json()["status"],"cancelled")
        with patch("app.jobs.worker.run_graph") as graph:
            self.run_worker(row)
            graph.assert_not_called()
        self.assertFalse(self.repo.tickets)
    def test_cancel_during_inference_prevents_late_transition(self):
        from uuid import UUID
        row=self.submit()
        provider=DemoProvider()
        original=provider.plan
        def plan(ticket):
            self.repo.cancel(UUID(row["id"]))
            return original(ticket)
        provider.plan=plan
        self.assertEqual(self.run_worker(row,lambda:provider)["status"],"cancelled")
        self.assertEqual(self.review(row,"approve").status_code,409)
    def test_broker_failure_is_persisted(self):
        self.publish.side_effect=RuntimeError("private broker exception")
        row=self.submit()
        self.assertEqual(row["status"],"failed")
        self.assertNotIn("private broker",str(row))
        self.assertFalse(self.repo.tickets)
    def test_bad_requests_and_missing_job(self):
        self.assertEqual(self.client.post("/api/v1/jobs",json={"workflow_id":str(uuid4()),"ticket":"valid ticket"}).status_code,404)
        self.assertEqual(self.client.get("/api/v1/jobs/"+str(uuid4())).status_code,404)
        self.assertEqual(self.client.get("/api/v1/jobs?limit=51").status_code,422)
        row=self.submit()
        self.assertEqual(self.review(row,"execute").status_code,422)
        self.assertEqual(self.client.post("/api/v1/jobs/"+row["id"]+"/review",json={"decision":"approve","action":"refund"}).status_code,422)
        self.assertEqual(self.client.post("/api/v1/jobs",json={"workflow_id":str(self.repo.workflow_id),"ticket":"  "}).status_code,422)
        self.assertEqual(self.client.get("/api/v1/jobs").json()["total"],1)
    def test_celery_only_accepts_json_and_prefetch_one(self):
        self.assertEqual(celery_app.conf.accept_content,["json"])
        self.assertTrue(celery_app.conf.task_ignore_result)
        self.assertEqual(celery_app.conf.worker_prefetch_multiplier,1)
