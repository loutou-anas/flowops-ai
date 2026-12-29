"""Ordered, transactional, forward-only PostgreSQL schema migrations."""
from .db import connection

VERSION = 4
MIGRATIONS = {
    1: (
        """CREATE TABLE workflows (
            id UUID PRIMARY KEY,
            name VARCHAR(80) NOT NULL CHECK (length(trim(name)) > 0),
            description VARCHAR(400) NOT NULL DEFAULT '',
            status VARCHAR(20) NOT NULL CHECK (status = 'draft'),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )""",
        "CREATE INDEX workflows_created_at_idx ON workflows (created_at DESC, id)",
    ),
    2: (
        """CREATE TABLE executions (
            id UUID PRIMARY KEY,
            workflow_id UUID REFERENCES workflows(id) ON DELETE SET NULL,
            workflow_name VARCHAR(80) NOT NULL,
            provider VARCHAR(10) NOT NULL CHECK (provider IN ('demo', 'ollama')),
            mode VARCHAR(25) NOT NULL CHECK (mode IN ('deterministic_demo', 'local_llm')),
            model VARCHAR(100),
            status VARCHAR(12) NOT NULL CHECK (status IN ('running', 'completed', 'failed')),
            result JSONB,
            trace JSONB NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(trace) = 'array'),
            error VARCHAR(200),
            latency_ms INTEGER CHECK (latency_ms >= 0),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            finished_at TIMESTAMPTZ,
            CHECK (
                (status='running' AND finished_at IS NULL AND latency_ms IS NULL AND result IS NULL AND error IS NULL)
                OR (status='completed' AND finished_at IS NOT NULL AND latency_ms IS NOT NULL AND result IS NOT NULL AND error IS NULL)
                OR (status='failed' AND finished_at IS NOT NULL AND latency_ms IS NOT NULL AND result IS NULL AND error IS NOT NULL)
            )
        )""",
        "CREATE INDEX executions_created_at_idx ON executions (created_at DESC, id)",
        "CREATE INDEX executions_workflow_idx ON executions (workflow_id)",
    ),

    3: (
        """CREATE TABLE jobs (
            id UUID PRIMARY KEY,
            workflow_id UUID REFERENCES workflows(id) ON DELETE SET NULL,
            workflow_name VARCHAR(80) NOT NULL,
            status VARCHAR(20) NOT NULL CHECK (status IN
                ('queued','running','pending_review','approved','rejected','failed','cancelled')),
            ticket VARCHAR(2000),
            attempt SMALLINT NOT NULL DEFAULT 1 CHECK (attempt BETWEEN 1 AND 3),
            retry_of UUID UNIQUE REFERENCES jobs(id),
            result JSONB,
            trace JSONB NOT NULL DEFAULT '[]'::jsonb CHECK(jsonb_typeof(trace)='array'),
            error VARCHAR(200),
            simulated_action VARCHAR(40),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            started_at TIMESTAMPTZ,
            reviewed_at TIMESTAMPTZ,
            CHECK ((status IN ('queued','running')) = (ticket IS NOT NULL)),
            CHECK (ticket IS NULL OR length(trim(ticket)) BETWEEN 8 AND 2000),
            CHECK ((status IN ('pending_review','approved','rejected')) = (result IS NOT NULL)),
            CHECK ((status='failed') = (error IS NOT NULL)),
            CHECK ((status IN ('approved','rejected')) = (reviewed_at IS NOT NULL)),
            CHECK ((status='approved' AND simulated_action='record_reviewed_recommendation'
                    AND simulated_action IS NOT NULL)
                OR (status<>'approved' AND simulated_action IS NULL)),
            CHECK ((attempt=1 AND retry_of IS NULL) OR (attempt>1 AND retry_of IS NOT NULL))
        )""",
        """CREATE TABLE job_events (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            job_id UUID NOT NULL REFERENCES jobs(id),
            status VARCHAR(20) NOT NULL CHECK (status IN
                ('queued','running','pending_review','approved','rejected','failed','cancelled')),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )""",
        "CREATE INDEX jobs_created_at_idx ON jobs(created_at DESC,id)",
        "CREATE INDEX jobs_workflow_idx ON jobs(workflow_id)",
        "CREATE INDEX job_events_job_idx ON job_events(job_id,id)",
    ),

    4: (
        """CREATE TABLE accounts (
            id UUID PRIMARY KEY,
            username VARCHAR(64) UNIQUE NOT NULL CHECK(username ~ '^[a-z0-9][a-z0-9_.-]*$'),
            role VARCHAR(12) NOT NULL CHECK(role IN ('admin','operator','reviewer')),
            password_hash TEXT NOT NULL,
            active BOOLEAN NOT NULL DEFAULT true,
            token_version INTEGER NOT NULL DEFAULT 1 CHECK(token_version>=1),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )""",
        "ALTER TABLE jobs ADD COLUMN submitted_by VARCHAR(64) REFERENCES accounts(username)",
        "ALTER TABLE jobs ADD COLUMN reviewed_by VARCHAR(64) REFERENCES accounts(username)",
        "ALTER TABLE job_events ADD COLUMN actor VARCHAR(64) REFERENCES accounts(username)",
    ),
}


def pending_versions(applied: list[int]) -> list[int]:
    if applied != list(range(1, len(applied) + 1)) or any(v > VERSION for v in applied):
        raise RuntimeError("Unsupported schema history; inspect before migrating.")
    return list(range(len(applied) + 1, VERSION + 1))


def migrate() -> None:
    with connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(71805261)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """)
        applied = [row["version"] for row in conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall()]
        for version in pending_versions(applied):
            for statement in MIGRATIONS[version]:
                conn.execute(statement)
            conn.execute("INSERT INTO schema_migrations(version) VALUES (%s)", (version,))
    print(f"Database schema is at version {VERSION}.", flush=True)


if __name__ == "__main__":
    migrate()
