"""Integration tests for FastAPI application setup and health-check endpoint."""

from app.core.config import get_settings
from app.db.session import reset_db_cache
from app.main import create_app
from fastapi.testclient import TestClient


def test_health_check_returns_ok(monkeypatch) -> None:
    """GET /api/v1/health returns HTTP 200 with structured readiness metadata."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    reset_db_cache()

    client = TestClient(create_app())
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == "0.1.0"
    assert payload["modules"]["api"] == "ready"
    assert payload["modules"]["pricing_engine"] == "ready"
    assert payload["modules"]["database"] == "not_configured"
    assert "timestamp_utc" in payload


def test_cors_allows_configured_frontend_origin() -> None:
    """Preflight CORS request from http://localhost:3000 is allowed."""
    client = TestClient(create_app())
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_comma_separated_cors_origins_env_parsing(monkeypatch) -> None:
    """Comma-separated CORS_ORIGINS environment variable parses cleanly under pydantic-settings."""
    monkeypatch.setenv("CORS_ORIGINS", "http://127.0.0.1:13000,http://localhost:3000")
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.cors_origins == ["http://127.0.0.1:13000", "http://localhost:3000"]
    get_settings.cache_clear()
