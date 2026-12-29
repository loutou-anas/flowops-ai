"""Persist workflow drafts and validate database readiness."""
from uuid import UUID, uuid4
from .db import connection
from .schemas import WorkflowCreate


class WorkflowRepository:
    def ready(self) -> bool:
        with connection() as conn:
            version = conn.execute(
                "SELECT MAX(version) AS version FROM schema_migrations"
            ).fetchone()["version"]
            conn.execute("SELECT id FROM workflows LIMIT 0")
            conn.execute("SELECT id FROM executions LIMIT 0")
            conn.execute("SELECT id FROM jobs LIMIT 0")
            conn.execute("SELECT id FROM job_events LIMIT 0")
            conn.execute("SELECT id FROM accounts LIMIT 0")
            return version == 4

    def list(self, limit: int, offset: int):
        with connection() as conn:
            # A single transaction snapshot keeps the count and page consistent.
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            total = conn.execute("SELECT count(*) AS n FROM workflows").fetchone()["n"]
            items = conn.execute(
                "SELECT id, name, description, status, created_at FROM workflows "
                "ORDER BY created_at DESC, id LIMIT %s OFFSET %s",
                (limit, offset),
            ).fetchall()
            return {"items": items, "total": total, "limit": limit, "offset": offset}

    def create(self, data: WorkflowCreate):
        with connection() as conn:
            return conn.execute(
                "INSERT INTO workflows (id, name, description, status) "
                "VALUES (%s, %s, %s, 'draft') "
                "RETURNING id, name, description, status, created_at",
                (uuid4(), data.name, data.description),
            ).fetchone()

    def delete(self, workflow_id: UUID) -> bool:
        with connection() as conn:
            result = conn.execute(
                "DELETE FROM workflows WHERE id=%s AND status='draft'", (workflow_id,)
            )
            return result.rowcount == 1


def get_repository() -> WorkflowRepository:
    return WorkflowRepository()
