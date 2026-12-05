"""Relational ORM models for Supabase PostgreSQL."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, TimestampMixin

JSONType = JSON().with_variant(JSONB(), "postgresql")


class BondModel(TimestampMixin, Base):
    """Registered bond term sheet and market conventions."""

    __tablename__ = "bonds"
    __table_args__ = (
        CheckConstraint("face_value > 0", name="ck_bonds_face_value_positive"),
        CheckConstraint("coupon_rate >= 0", name="ck_bonds_coupon_rate_non_negative"),
        CheckConstraint("maturity_date > issue_date", name="ck_bonds_maturity_after_issue"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    isin_or_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    issuer: Mapped[str] = mapped_column(String(160), nullable=False)
    face_value: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    coupon_rate: Mapped[Decimal] = mapped_column(Numeric(18, 10), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    dated_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    first_coupon_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    maturity_date: Mapped[date] = mapped_column(Date, nullable=False)
    coupon_frequency: Mapped[str] = mapped_column(String(16), nullable=False)
    day_count_convention: Mapped[str] = mapped_column(String(24), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    default_market_yield: Mapped[Decimal | None] = mapped_column(Numeric(18, 10), nullable=True)
    data_origin: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTUAL")

    pricing_requests: Mapped[list["PricingRequestModel"]] = relationship(
        back_populates="bond",
        cascade="all, delete-orphan",
    )


class MarketDataSnapshotModel(CreatedAtMixin, Base):
    """Market yield and reference-rate snapshots tagged with source provenance."""

    __tablename__ = "market_data_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    instrument_or_tenor: Mapped[str] = mapped_column(String(80), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    market_yield: Mapped[Decimal] = mapped_column(Numeric(18, 10), nullable=False)
    reference_rate_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reference_rate_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 10), nullable=True)
    data_source: Mapped[str] = mapped_column(String(16), nullable=False, default="SAMPLE")
    source_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PricingRequestModel(CreatedAtMixin, Base):
    """Audit record for a bond valuation request."""

    __tablename__ = "pricing_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bond_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bonds.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    bond_identifier_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    market_data_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("market_data_snapshots.id", ondelete="SET NULL"),
        nullable=True,
    )
    settlement_date: Mapped[date] = mapped_column(Date, nullable=False)
    input_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    input_yield: Mapped[Decimal | None] = mapped_column(Numeric(18, 10), nullable=True)
    input_clean_price: Mapped[Decimal | None] = mapped_column(Numeric(24, 10), nullable=True)
    compounding_convention: Mapped[str] = mapped_column(String(24), nullable=False)

    bond: Mapped[BondModel | None] = relationship(back_populates="pricing_requests")
    result: Mapped["PricingResultModel | None"] = relationship(
        back_populates="request",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PricingResultModel(CreatedAtMixin, Base):
    """Calculated clean/dirty price, YTM, duration, convexity, and sensitivity grid."""

    __tablename__ = "pricing_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pricing_requests.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    dirty_price: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    clean_price: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    accrued_interest: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    ytm: Mapped[Decimal] = mapped_column(Numeric(18, 10), nullable=False)
    macaulay_duration: Mapped[Decimal] = mapped_column(Numeric(18, 10), nullable=False)
    modified_duration: Mapped[Decimal] = mapped_column(Numeric(18, 10), nullable=False)
    convexity: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    dv01: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    sensitivity_profile: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    computation_time_us: Mapped[int] = mapped_column(Integer, nullable=False)

    request: Mapped[PricingRequestModel] = relationship(back_populates="result")
    cash_flows: Mapped[list["CashFlowScheduleModel"]] = relationship(
        back_populates="pricing_result",
        cascade="all, delete-orphan",
        order_by="CashFlowScheduleModel.period_index",
    )


class CashFlowScheduleModel(Base):
    """Persisted per-period cash-flow and present-value rows for a valuation."""

    __tablename__ = "cash_flow_schedules"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pricing_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pricing_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_index: Mapped[int] = mapped_column(Integer, nullable=False)
    accrual_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    day_count_fraction: Mapped[Decimal] = mapped_column(Numeric(18, 12), nullable=False)
    coupon_amount: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    principal_amount: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    total_cash_flow: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    time_to_payment_years: Mapped[Decimal] = mapped_column(Numeric(18, 12), nullable=False)
    discount_factor: Mapped[Decimal] = mapped_column(Numeric(24, 12), nullable=False)
    present_value: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    is_stub: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    pricing_result: Mapped[PricingResultModel] = relationship(back_populates="cash_flows")


class DemandElasticityScenarioModel(CreatedAtMixin, Base):
    """Persisted demand elasticity scenario runs (distinct from yield sensitivity)."""

    __tablename__ = "demand_elasticity_scenarios"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bond_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bonds.id", ondelete="SET NULL"),
        nullable=True,
    )
    pricing_result_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("pricing_results.id", ondelete="SET NULL"),
        nullable=True,
    )
    model_type: Mapped[str] = mapped_column(String(24), nullable=False)
    baseline_price: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    baseline_quantity: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    elasticity_coefficient: Mapped[Decimal] = mapped_column(Numeric(18, 10), nullable=False)
    data_classification: Mapped[str] = mapped_column(String(16), nullable=False, default="SYNTHETIC")
    assumptions: Mapped[str] = mapped_column(Text, nullable=False)
    scenario_points: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
