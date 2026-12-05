"""Pydantic schemas for dashboard summary and updated health response."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.bond import BondResponse
from app.schemas.market_data import MarketDataResponse
from app.schemas.pricing import PricingHistoryItemResponse


class ModuleStatus(BaseModel):
    """Readiness state for each major backend subsystem."""

    api: Literal["ready"]
    pricing_engine: Literal["pending_implementation", "ready"]
    database: Literal["not_configured", "connected", "error"]


class HealthResponse(BaseModel):
    """Structured health-check payload returned by GET /api/v1/health."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str
    timestamp_utc: datetime
    modules: ModuleStatus
    database_detail: str | None = None


class DashboardSummaryResponse(BaseModel):
    """Aggregated backend overview for the main Dashboard page."""

    database_status: Literal["not_configured", "connected", "error"]
    database_message: str | None = None
    bond_count: int
    pricing_run_count: int
    market_snapshot_count: int
    elasticity_scenario_count: int
    recent_bonds: list[BondResponse]
    recent_pricing_runs: list[PricingHistoryItemResponse]
    recent_market_snapshots: list[MarketDataResponse]
