"""Alembic migration environment reading DATABASE_URL from app settings."""

import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from app.core.config import get_settings
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import normalize_database_url
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool

# Load backend/.env relative to this file's location (not terminal CWD),
# preserving any already-set system environment variables (override=False).
BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(dotenv_path=BACKEND_DIR / ".env", override=False)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolved_url() -> str:
    raw_url = os.getenv("DATABASE_URL") or get_settings().database_url
    if not raw_url or not raw_url.strip():
        raise RuntimeError(
            "DATABASE_URL must be set (e.g. in backend/.env) to run Alembic migrations."
        )
    return normalize_database_url(raw_url)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = _resolved_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _resolved_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
