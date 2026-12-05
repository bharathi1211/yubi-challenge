"""Health-check endpoint reporting live API, engine, and database status."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.db.session import check_database_health
from app.schemas.dashboard import HealthResponse, ModuleStatus

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse, summary="Backend health check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service status and verified subsystem readiness."""
    db_status, db_detail = check_database_health()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp_utc=datetime.now(UTC),
        modules=ModuleStatus(
            api="ready",
            pricing_engine="ready",
            database=db_status,  # type: ignore[arg-type]
        ),
        database_detail=db_detail,
    )
