"""Environment-based configuration."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    pool_size: int
    pool_recycle_seconds: int
    echo_sql: bool


def load_settings(url_variable: str = "DATABASE_URL") -> Settings:
    url = os.environ.get(url_variable) or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    if not url.startswith("mysql+"):
        raise RuntimeError("Only MySQL 8 URLs (mysql+driver://) are supported")
    return Settings(
        database_url=url,
        pool_size=int(os.environ.get("DB_POOL_SIZE", "5")),
        pool_recycle_seconds=int(os.environ.get("DB_POOL_RECYCLE", "1800")),
        echo_sql=os.environ.get("DB_ECHO", "false").lower() == "true",
    )
