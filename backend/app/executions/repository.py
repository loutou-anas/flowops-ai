"""Durable execution metadata, never raw ticket text or model prose."""
from uuid import UUID, uuid4
from ..db import connection
from ..agents.schemas import AgentStatus, TriageResult
from .schemas import TraceStep


class ExecutionRepository:
    def start(self, workflow_id: UUID, provider: AgentStatus):
        with connection() as conn:
            return conn.execute(
                """INSERT INTO executions(id,workflow_id,workflow_name,provider,mode,model,status)
                   SELECT %s,id,name,%s,%s,%s,'running' FROM workflows WHERE id=%s
                   RETURNING *""",
                (uuid4(), provider.provider, provider.mode, provider.model, workflow_id),
            ).fetchone()

    def finish(self, execution_id: UUID, trace: list[TraceStep], latency_ms: int,
               result: TriageResult | None = None, error: str | None = None):
        from psycopg.types.json import Jsonb

        if (result is None) == (error is None):
            raise ValueError("Specify exactly one terminal result or error.")
        with connection() as conn:
            row = conn.execute(
                """UPDATE executions SET status=%s, result=%s, trace=%s, error=%s,
                   latency_ms=%s, finished_at=now() WHERE id=%s AND status='running'
                   RETURNING *""",
                ("completed" if result is not None else "failed",
                 Jsonb(result.model_dump(mode="json")) if result is not None else None,
                 Jsonb([step.model_dump(mode="json") for step in trace]), error, latency_ms, execution_id),
            ).fetchone()
            if row is None:
                raise RuntimeError("Execution no longer running.")
            return row

    def list(self, limit: int, offset: int):
        with connection() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            total = conn.execute("SELECT count(*) AS n FROM executions").fetchone()["n"]
            rows = conn.execute(
                "SELECT * FROM executions ORDER BY created_at DESC,id LIMIT %s OFFSET %s",
                (limit, offset),
            ).fetchall()
            return {"items": rows, "total": total, "limit": limit, "offset": offset}

    def get(self, execution_id: UUID):
        with connection() as conn:
            return conn.execute("SELECT * FROM executions WHERE id=%s", (execution_id,)).fetchone()


def get_execution_repository() -> ExecutionRepository:
    return ExecutionRepository()
