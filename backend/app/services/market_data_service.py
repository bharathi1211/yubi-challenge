"""Service layer for Market Data Snapshot management."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import MarketDataSnapshotModel
from app.engine.conventions import MarketDataSource
from app.schemas.market_data import MarketDataCreate


def create_market_snapshot(
    db: Session, payload: MarketDataCreate
) -> MarketDataSnapshotModel:
    """Persist a market data snapshot with explicit provenance classification."""
    record = MarketDataSnapshotModel(
        valuation_date=payload.valuation_date,
        instrument_or_tenor=payload.instrument_or_tenor,
        currency=payload.currency,
        market_yield=payload.market_yield,
        reference_rate_name=payload.reference_rate_name,
        reference_rate_value=payload.reference_rate_value,
        data_source=payload.data_source.value,
        source_notes=payload.source_notes,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_market_snapshots(
    db: Session,
    *,
    data_source: MarketDataSource | None = None,
    limit: int = 100,
) -> list[MarketDataSnapshotModel]:
    """List market data snapshots ordered by valuation_date descending."""
    stmt = select(MarketDataSnapshotModel).order_by(
        MarketDataSnapshotModel.valuation_date.desc(),
        MarketDataSnapshotModel.created_at.desc(),
    )
    if data_source is not None:
        stmt = stmt.where(MarketDataSnapshotModel.data_source == data_source.value)
    stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())
