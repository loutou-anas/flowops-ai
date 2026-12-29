"""Short-lived PostgreSQL connections with bounded timeouts."""
from contextlib import contextmanager
from .settings import Settings


@contextmanager
def connection():
    import psycopg
    from psycopg.rows import dict_row

    settings = Settings.from_env()
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        connect_timeout=3,
        options="-c statement_timeout=5000",
        row_factory=dict_row,
    ) as conn:
        yield conn
