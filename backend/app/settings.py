"""Configuration for the local development environment."""
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str

    @classmethod
    def from_env(cls) -> "Settings":
        password = os.getenv("POSTGRES_PASSWORD", "")
        if not password or password == "replace-with-generated-password":
            raise RuntimeError("Generate a private POSTGRES_PASSWORD before starting.")
        return cls(
            db_host=os.getenv("DB_HOST", "localhost"),
            db_port=int(os.getenv("DB_PORT", "5432")),
            db_name=os.getenv("POSTGRES_DB", "flowops"),
            db_user=os.getenv("POSTGRES_USER", "flowops"),
            db_password=password,
        )
