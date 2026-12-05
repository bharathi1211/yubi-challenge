"""Bond pricing, cash-flow schedule, and pricing history endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db, get_optional_db
from app.schemas.pricing import (
    CashFlowItemResponse,
    CashFlowScheduleResponse,
    PricingCalculateRequest,
    PricingCalculationResponse,
    PricingHistoryListResponse,
)
from app.services import pricing_service

router = APIRouter(prefix="/pricing", tags=["Pricing"])


@router.post("/calculate", response_model=PricingCalculationResponse)
def calculate_bond_pricing(
    payload: PricingCalculateRequest,
    db: Session | None = Depends(get_optional_db),
) -> PricingCalculationResponse:
    """Calculate clean/dirty price, accrued interest, YTM, schedule, and risk metrics."""
    return pricing_service.calculate_and_optionally_persist(db, payload)


@router.get("/history", response_model=PricingHistoryListResponse)
def get_pricing_history(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PricingHistoryListResponse:
    """List recent persisted pricing calculations."""
    items = pricing_service.list_pricing_history(db, limit=limit)
    return PricingHistoryListResponse(items=items, total=len(items))


@router.get("/results/{result_id}/cash-flows", response_model=CashFlowScheduleResponse)
def get_result_cash_flows(
    result_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CashFlowScheduleResponse:
    """Retrieve the persisted cash-flow schedule for a pricing result."""
    rows = pricing_service.get_cash_flows_for_result(db, result_id)
    return CashFlowScheduleResponse(
        pricing_result_id=result_id,
        items=[CashFlowItemResponse.model_validate(row) for row in rows],
    )
