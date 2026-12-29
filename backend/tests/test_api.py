import os
from unittest.mock import patch
from app.auth.security import current_user
from app.auth.schemas import User
from uuid import UUID
from datetime import datetime, timezone
import unittest
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.repository import get_repository


class FakeRepository:
    def __init__(self):
        self.items = []
        self.available = True

    def ready(self):
        return self.available

    def list(self, limit, offset):
        if not self.available:
            raise RuntimeError("internal failure")
        return {"items": self.items[offset:offset + limit], "total": len(self.items), "limit": limit, "offset": offset}

    def create(self, data):
        if not self.available:
            raise RuntimeError("internal failure")
        row = {"id": uuid4(), **data.model_dump(), "status": "draft", "created_at": datetime.now(timezone.utc)}
        self.items.insert(0, row)
        return row

    def delete(self, workflow_id):
        if not self.available:
            raise RuntimeError("internal failure")
        old = len(self.items)
        self.items = [item for item in self.items if item["id"] != workflow_id]
        return old != len(self.items)


class APITests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"FLOWOPS_JWT_SECRET":"a"*64})
        self.env.start()
        self.repo = FakeRepository()
        app.dependency_overrides[get_repository] = lambda: self.repo
        app.dependency_overrides[current_user] = lambda: User(id=UUID(int=1),username="test-admin",role="admin",active=True)
        self.client = TestClient(app)

    def tearDown(self):
        self.env.stop()
        self.client.close()
        app.dependency_overrides.pop(current_user,None)
        app.dependency_overrides.clear()

    def test_health(self):
        self.assertEqual(self.client.get("/health").json()["version"], "0.5.0")

    def test_ready(self):
        self.assertEqual(self.client.get("/ready").status_code, 200)

    def test_database_failure(self):
        self.repo.available = False
        self.assertEqual(self.client.get("/ready").status_code, 503)
        result = self.client.get("/api/v1/workflows")
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("internal failure", result.text)

    def test_create_list_delete(self):
        response = self.client.post("/api/v1/workflows", json={"name": " Ticket triage ", "description": "Review requests"})
        self.assertEqual(response.status_code, 201)
        row = response.json()
        self.assertEqual(row["name"], "Ticket triage")
        self.assertEqual(row["status"], "draft")
        page = self.client.get("/api/v1/workflows").json()
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["id"], row["id"])
        self.assertEqual(self.client.delete("/api/v1/workflows/" + row["id"]).status_code, 204)
        self.assertEqual(self.client.get("/api/v1/workflows").json()["total"], 0)

    def test_invalid_names_and_extra_fields(self):
        for payload in [{"name": "   "}, {"name": "x" * 81}, {"name": "Good", "status": "active"}, {"name": "Good", "description": "x" * 401}]:
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post("/api/v1/workflows", json=payload).status_code, 422)

    def test_pagination_bounds(self):
        for query in ["limit=0", "limit=101", "offset=-1"]:
            with self.subTest(query=query):
                self.assertEqual(self.client.get("/api/v1/workflows?" + query).status_code, 422)

    def test_missing_and_invalid_identifiers(self):
        self.assertEqual(self.client.delete("/api/v1/workflows/" + str(uuid4())).status_code, 404)
        self.assertEqual(self.client.delete("/api/v1/workflows/invalid").status_code, 422)

    def test_create_failure(self):
        self.repo.available = False
        self.assertEqual(self.client.post("/api/v1/workflows", json={"name": "Draft"}).status_code, 503)


if __name__ == "__main__":
    unittest.main()
