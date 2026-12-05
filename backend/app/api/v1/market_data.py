"""Market data snapshot management endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.engine.conventions import MarketDataSource
from app.schemas.market_data import (
    MarketDataCreate,
    MarketDataListResponse,
    MarketDataResponse,
)
from app.services import market_data_service

router = APIRouter(prefix="/market-data", tags=["Market Data"])


@router.post("", response_model=MarketDataResponse, status_code=status.HTTP_201_CREATED)
def create_market_snapshot(
    payload: MarketDataCreate, db: Session = Depends(get_db)
) -> MarketDataResponse:
    """Store a market yield/reference-rate snapshot with explicit provenance."""
    record = market_data_service.create_market_snapshot(db, payload)
    return MarketDataResponse.model_validate(record)


@router.get("", response_model=MarketDataListResponse)
def list_market_snapshots(
    data_source: MarketDataSource | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> MarketDataListResponse:
    """List market data snapshots optionally filtered by data_source."""
    items = market_data_service.list_market_snapshots(
        db, data_source=data_source, limit=limit
    )
    return MarketDataListResponse(
        items=[MarketDataResponse.model_validate(item) for item in items],
        total=len(items),
    )
