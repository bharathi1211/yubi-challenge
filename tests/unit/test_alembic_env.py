"""Unit tests verifying Alembic env.py .env loading and precedence rules."""

import os
from pathlib import Path

from dotenv import load_dotenv


def test_alembic_env_resolves_backend_dir() -> None:
    """Path(__file__).resolve().parents[1] from backend/alembic/env.py points to backend/."""
    env_py = Path(__file__).resolve().parents[2] / "backend" / "alembic" / "env.py"
    backend_dir = env_py.resolve().parents[1]
    assert backend_dir.name == "backend"
    assert (backend_dir / "alembic.ini").exists()


def test_alembic_env_path_resolution_and_override_false(tmp_path: Path, monkeypatch) -> None:
    """Loading .env with override=False populates missing DATABASE_URL and preserves existing."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        'DATABASE_URL="postgresql://user:pass@from-dotenv:5432/postgres"\n',
        encoding="utf-8",
    )

    # Case 1: unset env var gets populated from .env
    monkeypatch.delenv("DATABASE_URL", raising=False)
    load_dotenv(dotenv_path=env_file, override=False)
    assert "from-dotenv" in os.environ.get("DATABASE_URL", "")

    # Case 2: already-set system env var is preserved
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@from-system:5432/postgres")
    load_dotenv(dotenv_path=env_file, override=False)
    assert "from-system" in os.environ.get("DATABASE_URL", "")
