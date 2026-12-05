"""Pydantic schemas for market data snapshots."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.conventions import MarketDataSource
from app.schemas.common import StrictDecimal


class MarketDataCreate(BaseModel):
    """Payload to create a market data snapshot."""

    valuation_date: date
    instrument_or_tenor: str = Field(..., min_length=1, max_length=80)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    market_yield: StrictDecimal
    reference_rate_name: str | None = Field(default=None, max_length=64)
    reference_rate_value: StrictDecimal | None = None
    data_source: MarketDataSource = MarketDataSource.SAMPLE
    source_notes: str | None = None

    @model_validator(mode="after")
    def normalize(self) -> "MarketDataCreate":
        self.currency = self.currency.strip().upper()
        self.instrument_or_tenor = self.instrument_or_tenor.strip()
        return self


class MarketDataResponse(BaseModel):
    """Serialized market data snapshot."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    valuation_date: date
    instrument_or_tenor: str
    currency: str
    market_yield: StrictDecimal
    reference_rate_name: str | None
    reference_rate_value: StrictDecimal | None
    data_source: MarketDataSource
    source_notes: str | None
    created_at: datetime


class MarketDataListResponse(BaseModel):
    """Market data listing response."""

    items: list[MarketDataResponse]
    total: int
