"""Versioned, transactional database foundation migration."""
from .db import connection

VERSION = 1
DDL = """
CREATE TABLE workflows (
    id UUID PRIMARY KEY,
    name VARCHAR(80) NOT NULL CHECK (length(trim(name)) > 0),
    description VARCHAR(400) NOT NULL DEFAULT '',
    status VARCHAR(20) NOT NULL CHECK (status = 'draft'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX workflows_created_at_idx ON workflows (created_at DESC, id);
"""


def migrate() -> None:
    with connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(71805261)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """)
        current = conn.execute(
            "SELECT MAX(version) AS version FROM schema_migrations"
        ).fetchone()["version"]
        if current is not None and current != VERSION:
            raise RuntimeError("Unsupported schema version; inspect migrations before starting.")
        if current is None:
            for statement in DDL.split(";"):
                if statement.strip():
                    conn.execute(statement)
            conn.execute("INSERT INTO schema_migrations(version) VALUES (%s)", (VERSION,))
    print("Database schema is at version 1.", flush=True)


if __name__ == "__main__":
    migrate()
