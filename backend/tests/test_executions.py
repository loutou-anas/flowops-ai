from app.auth.security import current_user
from app.auth.schemas import User
from uuid import UUID
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.agents.providers import DemoProvider, ProviderInvalid
from app.agents.routes import resolve_provider, semaphore
from app.agents.schemas import Plan
from app.executions.repository import get_execution_repository
from app.migrate import pending_versions


class FakeExecutionRepository:
    def __init__(self):
        self.workflow_id = uuid4()
        self.rows = []
        self.fail_finish = False

    def start(self, workflow_id, provider):
        if workflow_id != self.workflow_id:
            return None
        row = {"id": uuid4(), "workflow_id": workflow_id, "workflow_name": "Test triage",
               **provider.model_dump(exclude={"available"}), "status": "running", "result": None,
               "trace": [], "error": None, "latency_ms": None, "created_at": datetime.now(timezone.utc), "finished_at": None}
        self.rows.insert(0, row)
        return row.copy()

    def finish(self, execution_id, trace, latency_ms, result=None, error=None):
        if self.fail_finish:
            raise RuntimeError("private storage failure")
        row = next(row for row in self.rows if row["id"] == execution_id)
        row.update(status="completed" if result else "failed", result=result.model_dump(mode="json") if result else None,
                   trace=[s.model_dump() for s in trace], error=error, latency_ms=latency_ms, finished_at=datetime.now(timezone.utc))
        return row

    def list(self, limit, offset):
        return {"items": self.rows[offset:offset+limit], "total": len(self.rows), "limit": limit, "offset": offset}

    def get(self, execution_id):
        return next((row for row in self.rows if row["id"] == execution_id), None)


class ExecutionTests(TestCase):
    def setUp(self):
        self.repo = FakeExecutionRepository()
        self.provider = DemoProvider()
        app.dependency_overrides[get_execution_repository] = lambda: self.repo
        app.dependency_overrides[resolve_provider] = lambda: self.provider
        app.dependency_overrides[current_user] = lambda: User(id=UUID(int=1),username="test-admin",role="admin",active=True)
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.pop(current_user,None)
        app.dependency_overrides.pop(get_execution_repository, None)
        app.dependency_overrides.pop(resolve_provider, None)

    def run_ticket(self, text, workflow_id=None):
        return self.client.post("/api/v1/executions", json={"workflow_id": str(workflow_id or self.repo.workflow_id), "ticket": text})

    def test_tool_branch_persisted(self):
        response = self.run_ticket("My order ORD-1001 is late, please check it.")
        self.assertEqual(response.status_code, 201)
        row = response.json()
        self.assertEqual(row["status"], "completed")
        self.assertEqual([step["node"] for step in row["trace"]], ["intake","classify","authorize","tool","recommend"])
        self.assertEqual(row["result"]["tool"]["evidence"]["order_status"], "IN_TRANSIT")
        read = self.client.get("/api/v1/executions/"+row["id"]).json()
        self.assertEqual(read, row)
        self.assertNotIn("ticket", read)
        self.assertEqual(self.client.get("/api/v1/executions").json()["total"], 1)

    def test_no_tool_branch(self):
        row = self.run_ticket("Please explain my invoice.").json()
        self.assertEqual([s["node"] for s in row["trace"]][-2:], ["skip","recommend"])
        self.assertEqual(row["result"]["tool"]["status"], "not_requested")

    def test_blocked_branch_never_dispatches(self):
        with patch.object(self.provider,"plan",return_value=Plan(intent="billing_issue",priority="normal",tool="lookup_policy")):
            with patch("app.executions.graph.dispatch") as dispatch:
                row = self.run_ticket("Please explain my invoice.").json()
                dispatch.assert_not_called()
        self.assertEqual(row["result"]["tool"]["status"], "blocked")
        self.assertEqual([s["node"] for s in row["trace"]][-2:], ["blocked","recommend"])

    def test_invalid_output_persists_failed_execution(self):
        with patch.object(self.provider,"plan",side_effect=ProviderInvalid("private ticket text")):
            row = self.run_ticket("This request has enough content.").json()
        self.assertEqual(row["status"], "failed")
        self.assertIsNone(row["result"])
        self.assertEqual(row["trace"][-1]["status"], "error")
        self.assertNotIn("private ticket", str(row))

    def test_missing_workflow_no_model_call(self):
        with patch.object(self.provider,"plan") as plan:
            self.assertEqual(self.run_ticket("Please check my order.",uuid4()).status_code,404)
            plan.assert_not_called()
        self.assertEqual(len(self.repo.rows),0)

    def test_validation_and_missing_run(self):
        self.assertEqual(self.run_ticket("  ").status_code,422)
        self.assertEqual(self.client.get("/api/v1/executions/not-a-uuid").status_code,422)
        self.assertEqual(self.client.get("/api/v1/executions/"+str(uuid4())).status_code,404)
        self.assertEqual(self.client.get("/api/v1/executions?limit=51").status_code,422)

    def test_busy_shared_semaphore(self):
        self.assertTrue(semaphore.acquire(blocking=False))
        try:
            self.assertEqual(self.run_ticket("Check my order please.").status_code,429)
        finally:
            semaphore.release()

    def test_finish_failure_is_not_a_success_response(self):
        self.repo.fail_finish=True
        response=self.run_ticket("Please explain the invoice.")
        self.assertEqual(response.status_code,503)
        self.assertEqual(self.repo.rows[0]["status"],"running")
        self.assertNotIn("private storage",response.text)


class MigrationTests(TestCase):
    def test_valid_history(self):
        self.assertEqual(pending_versions([]),[1,2,3,4])
        self.assertEqual(pending_versions([1]),[2,3,4])
        self.assertEqual(pending_versions([1,2]),[3,4])
        self.assertEqual(pending_versions([1,2,3]),[4])
        self.assertEqual(pending_versions([1,2,3,4]),[])

    def test_invalid_or_future_history(self):
        for revisions in ([2],[1,3],[1,1],[1,2,3,4,5]):
            with self.subTest(revisions=revisions):
                with self.assertRaises(RuntimeError):
                    pending_versions(revisions)
