"""Job state and transition audit live in PostgreSQL, not in Redis."""
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from ..db import connection
from ..agents.schemas import TriageResult
from ..executions.schemas import TraceStep

# Explicit projection prevents queued ticket text from leaking through read endpoints.
COLUMNS = """id,workflow_id,workflow_name,status,attempt,retry_of,result,trace,error,
simulated_action,created_at,updated_at,started_at,reviewed_at,submitted_by,reviewed_by"""

class JobRepository:
    @staticmethod
    def event(conn, job_id, status, actor=None):
        conn.execute("INSERT INTO job_events(job_id,status,actor) VALUES (%s,%s,%s)", (job_id, status, actor))

    def create(self, workflow_id: UUID, ticket: str, actor: str):
        with connection() as conn:
            row = conn.execute(
                f"""INSERT INTO jobs(id,workflow_id,workflow_name,status,ticket,submitted_by)
                SELECT %s,id,name,'queued',%s,%s FROM workflows WHERE id=%s RETURNING {COLUMNS}""",
                (uuid4(),ticket,actor,workflow_id),
            ).fetchone()
            if row:
                self.event(conn, row["id"], "queued", actor)
            return row

    def claim(self, job_id: UUID):
        with connection() as conn:
            # Only the winning delivery may read the ticket and invoke the model.
            row = conn.execute(
                """UPDATE jobs SET status='running',started_at=now(),updated_at=now()
                WHERE id=%s AND status='queued' RETURNING id,ticket""", (job_id,),
            ).fetchone()
            if row:
                self.event(conn, job_id, "running")
            return row

    def finish(self, job_id: UUID, trace: list[TraceStep], result: TriageResult | None, error: str | None):
        if (result is None) == (error is None):
            raise ValueError("Specify exactly one outcome.")
        state = "pending_review" if result is not None else "failed"
        with connection() as conn:
            row = conn.execute(
                f"""UPDATE jobs SET status=%s,ticket=NULL,result=%s,trace=%s,error=%s,updated_at=now()
                WHERE id=%s AND status='running' RETURNING {COLUMNS}""",
                (state,Jsonb(result.model_dump(mode="json")) if result else None,
                 Jsonb([step.model_dump(mode="json") for step in trace]),error,job_id),
            ).fetchone()
            if row:
                self.event(conn, job_id, state)
            return row

    def publish_failure(self, job_id: UUID):
        with connection() as conn:
            row = conn.execute(
                """UPDATE jobs SET status='failed',ticket=NULL,error='Queue publication failed.',
                updated_at=now() WHERE id=%s AND status='queued' RETURNING id""", (job_id,),
            ).fetchone()
            if row:
                self.event(conn, job_id, "failed")

    def review(self, job_id: UUID, decision: str, actor: str):
        if decision not in {"approve","reject"}:
            raise ValueError("Unsupported review decision.")
        state = "approved" if decision == "approve" else "rejected"
        action = "record_reviewed_recommendation" if decision == "approve" else None
        # State transition and simulated action are one database transaction;
        # no external side effects and no second action task.
        with connection() as conn:
            row = conn.execute(
                f"""UPDATE jobs SET status=%s,simulated_action=%s,reviewed_by=%s,reviewed_at=now(),updated_at=now()
                WHERE id=%s AND status='pending_review' RETURNING {COLUMNS}""",
                (state,action,actor,job_id),
            ).fetchone()
            if row:
                self.event(conn, job_id, state, actor)
            return row

    def cancel(self, job_id: UUID, actor: str):
        with connection() as conn:
            row = conn.execute(
                f"""UPDATE jobs SET status='cancelled',ticket=NULL,updated_at=now()
                WHERE id=%s AND status IN ('queued','running') RETURNING {COLUMNS}""",(job_id,),
            ).fetchone()
            if row:
                self.event(conn, job_id, "cancelled", actor)
            return row

    def retry(self, job_id: UUID, ticket: str, actor: str):
        with connection() as conn:
            # Previous attempts remain immutable. At most one successor per attempt.
            row = conn.execute(
                f"""INSERT INTO jobs(id,workflow_id,workflow_name,status,ticket,attempt,retry_of,submitted_by)
                SELECT %s,workflow_id,workflow_name,'queued',%s,attempt+1,id,%s
                FROM jobs WHERE id=%s AND status IN ('failed','cancelled') AND attempt<3
                    AND workflow_id IS NOT NULL
                ON CONFLICT (retry_of) DO NOTHING RETURNING {COLUMNS}""",
                (uuid4(),ticket,actor,job_id),
            ).fetchone()
            if row:
                self.event(conn,row["id"],"queued",actor)
            return row

    def list(self, limit: int, offset: int):
        with connection() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            total = conn.execute("SELECT count(*) AS n FROM jobs").fetchone()["n"]
            items = conn.execute(
                f"SELECT {COLUMNS} FROM jobs ORDER BY created_at DESC,id LIMIT %s OFFSET %s",
                (limit,offset),
            ).fetchall()
            return {"items":items,"total":total,"limit":limit,"offset":offset}

    def get(self, job_id: UUID):
        with connection() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            row = conn.execute(f"SELECT {COLUMNS} FROM jobs WHERE id=%s",(job_id,)).fetchone()
            if row:
                row["events"] = conn.execute(
                    "SELECT status,created_at,actor FROM job_events WHERE job_id=%s ORDER BY id",(job_id,),
                ).fetchall()
            return row

def get_job_repository() -> JobRepository:
    return JobRepository()
