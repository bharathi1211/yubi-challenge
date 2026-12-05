"""Dashboard aggregation endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import (
    BondModel,
    DemandElasticityScenarioModel,
    MarketDataSnapshotModel,
    PricingResultModel,
)
from app.db.session import check_database_health, get_optional_db
from app.schemas.bond import BondResponse
from app.schemas.dashboard import DashboardSummaryResponse
from app.schemas.market_data import MarketDataResponse
from app.services import bond_service, market_data_service, pricing_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    db: Session | None = Depends(get_optional_db),
) -> DashboardSummaryResponse:
    """Return real database counts and recent activity, or explicit unconfigured state."""
    db_status, db_detail = check_database_health()
    if db is None or db_status != "connected":
        return DashboardSummaryResponse(
            database_status=db_status,  # type: ignore[arg-type]
            database_message=db_detail,
            bond_count=0,
            pricing_run_count=0,
            market_snapshot_count=0,
            elasticity_scenario_count=0,
            recent_bonds=[],
            recent_pricing_runs=[],
            recent_market_snapshots=[],
        )

    try:
        bond_count = int(db.scalar(select(func.count()).select_from(BondModel)) or 0)
        pricing_count = int(
            db.scalar(select(func.count()).select_from(PricingResultModel)) or 0
        )
        market_count = int(
            db.scalar(select(func.count()).select_from(MarketDataSnapshotModel)) or 0
        )
        elast_count = int(
            db.scalar(select(func.count()).select_from(DemandElasticityScenarioModel))
            or 0
        )

        recent_bonds = [
            BondResponse.model_validate(b) for b in bond_service.list_bonds(db, limit=5)
        ]
        recent_pricing = pricing_service.list_pricing_history(db, limit=5)
        recent_market = [
            MarketDataResponse.model_validate(m)
            for m in market_data_service.list_market_snapshots(db, limit=6)
        ]

        return DashboardSummaryResponse(
            database_status="connected",
            database_message=None,
            bond_count=bond_count,
            pricing_run_count=pricing_count,
            market_snapshot_count=market_count,
            elasticity_scenario_count=elast_count,
            recent_bonds=recent_bonds,
            recent_pricing_runs=recent_pricing,
            recent_market_snapshots=recent_market,
        )
    except SQLAlchemyError as exc:
        return DashboardSummaryResponse(
            database_status="error",
            database_message=f"Database query failed ({exc.__class__.__name__}). Ensure Alembic migrations are applied.",
            bond_count=0,
            pricing_run_count=0,
            market_snapshot_count=0,
            elasticity_scenario_count=0,
            recent_bonds=[],
            recent_pricing_runs=[],
            recent_market_snapshots=[],
        )
