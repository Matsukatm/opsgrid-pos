"""Alembic environment. Uses MIGRATION_DATABASE_URL, else DATABASE_URL."""
from logging.config import fileConfig

from alembic import context

from app import models  # noqa: F401  (registers tables)
from app.core.config import load_settings
from app.db.base import Base
from app.db.session import build_engine

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)

settings = load_settings("MIGRATION_DATABASE_URL")

if context.is_offline_mode():
    context.configure(url=settings.database_url, target_metadata=Base.metadata,
                      literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with build_engine(settings).connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata,
                          compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
