"""Engine and session management.

READ COMMITTED is deliberate: services lock a parent row and then read totals,
and those reads must see rows committed while they waited for the lock.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from typing import Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, load_settings

SQL_MODE = (
    "STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION,"
    "ONLY_FULL_GROUP_BY,NO_ZERO_DATE,NO_ZERO_IN_DATE"
)


def utcnow() -> datetime:
    """Naive UTC timestamp, the storage convention for every DATETIME column."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def build_engine(settings: Settings) -> Engine:
    engine = create_engine(
        settings.database_url,
        pool_size=settings.pool_size,
        pool_recycle=settings.pool_recycle_seconds,
        pool_pre_ping=True,
        echo=settings.echo_sql,
        isolation_level="READ COMMITTED",
    )

    @event.listens_for(engine, "connect")
    def _session_defaults(connection, _record) -> None:
        cursor = connection.cursor()
        try:
            cursor.execute("SET time_zone = '+00:00'")
            cursor.execute(f"SET SESSION sql_mode = '{SQL_MODE}'")
        finally:
            cursor.close()

    return engine


@lru_cache(maxsize=1)
def session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=build_engine(load_settings()), expire_on_commit=False)


@contextmanager
def session_scope() -> Iterator[Session]:
    """One transaction: commit on success, roll back on any error."""
    with session_factory()() as session, session.begin():
        yield session
