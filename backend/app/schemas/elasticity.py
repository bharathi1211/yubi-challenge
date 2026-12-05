"""Pydantic schemas for the Price Elasticity of Demand module."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, model_validator

from app.engine.conventions import ElasticityModelType, MarketDataSource
from app.schemas.common import StrictDecimal


class ElasticityAnalyzeRequest(BaseModel):
    """Request payload for demand elasticity scenario analysis."""

    model_type: ElasticityModelType = ElasticityModelType.ISOELASTIC
    baseline_price: StrictDecimal
    baseline_quantity: StrictDecimal
    elasticity_coefficient: StrictDecimal
    shock_pcts: list[StrictDecimal] | None = None
    custom_prices: list[StrictDecimal] | None = None
    bond_id: uuid.UUID | None = None
    pricing_result_id: uuid.UUID | None = None
    data_classification: MarketDataSource = MarketDataSource.SYNTHETIC
    persist: bool = False

    @model_validator(mode="after")
    def validate_params(self) -> "ElasticityAnalyzeRequest":
        if self.baseline_price <= Decimal("0"):
            raise ValueError("baseline_price must be strictly positive.")
        if self.baseline_quantity <= Decimal("0"):
            raise ValueError("baseline_quantity must be strictly positive.")
        return self


class ElasticityPointResponse(BaseModel):
    """Single scenario output row."""

    price_shock_pct: StrictDecimal
    price: StrictDecimal
    estimated_quantity: StrictDecimal
    quantity_pct_change: StrictDecimal
    point_elasticity: StrictDecimal
    notional_uptake: StrictDecimal


class ElasticityAnalyzeResponse(BaseModel):
    """Complete demand elasticity scenario output."""

    scenario_id: uuid.UUID | None = None
    persisted: bool
    model_type: ElasticityModelType
    baseline_price: StrictDecimal
    baseline_quantity: StrictDecimal
    elasticity_coefficient: StrictDecimal
    data_classification: MarketDataSource
    assumptions: str
    scenarios: list[ElasticityPointResponse]


class ElasticityScenarioRecordResponse(BaseModel):
    """Persisted demand elasticity scenario summary."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bond_id: uuid.UUID | None
    pricing_result_id: uuid.UUID | None
    model_type: str
    baseline_price: StrictDecimal
    baseline_quantity: StrictDecimal
    elasticity_coefficient: StrictDecimal
    data_classification: str
    assumptions: str
    scenario_points: list[dict[str, str]]
    created_at: datetime


class ElasticityScenarioListResponse(BaseModel):
    """Listing of saved elasticity scenarios."""

    items: list[ElasticityScenarioRecordResponse]
    total: int
