"""Price Elasticity of Demand endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db, get_optional_db
from app.schemas.elasticity import (
    ElasticityAnalyzeRequest,
    ElasticityAnalyzeResponse,
    ElasticityScenarioListResponse,
    ElasticityScenarioRecordResponse,
)
from app.services import elasticity_service

router = APIRouter(prefix="/elasticity", tags=["Demand Elasticity"])


@router.post("/analyze", response_model=ElasticityAnalyzeResponse)
def analyze_demand_elasticity(
    payload: ElasticityAnalyzeRequest,
    db: Session | None = Depends(get_optional_db),
) -> ElasticityAnalyzeResponse:
    """Evaluate Isoelastic or Linear demand scenarios and optionally persist."""
    return elasticity_service.run_elasticity_analysis(db, payload)


@router.get("/scenarios", response_model=ElasticityScenarioListResponse)
def list_scenarios(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ElasticityScenarioListResponse:
    """List persisted demand elasticity scenarios."""
    rows = elasticity_service.list_elasticity_scenarios(db, limit=limit)
    return ElasticityScenarioListResponse(
        items=[ElasticityScenarioRecordResponse.model_validate(row) for row in rows],
        total=len(rows),
    )
