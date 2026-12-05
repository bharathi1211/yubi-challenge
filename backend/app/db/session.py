"""Database session management for Supabase PostgreSQL via SQLAlchemy + psycopg."""

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when a database-dependent endpoint is called without DATABASE_URL."""


def normalize_database_url(raw_url: str) -> str:
    """Ensure SQLAlchemy uses the psycopg v3 dialect for PostgreSQL URLs."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


@lru_cache
def _build_engine_and_factory(database_url: str) -> tuple[Engine, sessionmaker[Session]]:
    normalized = normalize_database_url(database_url)
    connect_args: dict[str, object] = {}
    if normalized.startswith("postgresql+psycopg://"):
        # Disable server-side prepared statements for Supabase PgBouncer transaction pooler compatibility
        connect_args["prepare_threshold"] = None

    engine = create_engine(
        normalized,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return engine, factory


def reset_db_cache() -> None:
    """Clear cached SQLAlchemy engine/sessionmaker (useful when env changes in tests)."""
    _build_engine_and_factory.cache_clear()


def get_session_factory() -> sessionmaker[Session]:
    """Return configured sessionmaker or raise DatabaseNotConfiguredError."""
    settings = get_settings()
    if not settings.database_url or not settings.database_url.strip():
        raise DatabaseNotConfiguredError(
            "DATABASE_URL is not configured. Set DATABASE_URL to your Supabase PostgreSQL "
            "connection string in backend/.env and run Alembic migrations."
        )
    _, factory = _build_engine_and_factory(settings.database_url)
    return factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()


def get_optional_db() -> Generator[Session | None, None, None]:
    """FastAPI dependency yielding a database session if configured, else None."""
    settings = get_settings()
    if not settings.database_url or not settings.database_url.strip():
        yield None
        return
    _, factory = _build_engine_and_factory(settings.database_url)
    session = factory()
    try:
        yield session
    finally:
        session.close()


def check_database_health() -> tuple[str, str | None]:
    """Probe PostgreSQL connectivity without masking missing configuration."""
    settings = get_settings()
    if not settings.database_url or not settings.database_url.strip():
        return (
            "not_configured",
            "DATABASE_URL is unset; configure Supabase PostgreSQL in backend/.env.",
        )
    try:
        engine, _ = _build_engine_and_factory(settings.database_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return ("connected", None)
    except SQLAlchemyError as exc:
        return ("error", str(exc.__class__.__name__))
