"""Pydantic schemas for bond pricing, cash-flow schedules, and pricing history."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.conventions import CompoundingConvention, CouponFrequency, DayCountConvention
from app.schemas.common import StrictDecimal, StrictFractionDecimal


class InlineBondInput(BaseModel):
    """Inline bond term sheet for stateless pricing without a saved DB bond."""

    isin_or_code: str = Field(default="AD-HOC-BOND", min_length=1, max_length=32)
    issuer: str = Field(default="Ad-Hoc Instrument", min_length=1, max_length=160)
    face_value: StrictDecimal
    coupon_rate: StrictDecimal
    issue_date: date
    dated_date: date | None = None
    first_coupon_date: date | None = None
    maturity_date: date
    coupon_frequency: CouponFrequency
    day_count_convention: DayCountConvention
    currency: str = Field(default="INR", min_length=3, max_length=3)

    @model_validator(mode="after")
    def validate_inline(self) -> "InlineBondInput":
        if self.face_value <= Decimal("0"):
            raise ValueError("face_value must be strictly positive.")
        if self.coupon_rate < Decimal("0"):
            raise ValueError("coupon_rate cannot be negative.")
        if self.coupon_frequency == CouponFrequency.ZERO and self.coupon_rate != Decimal("0"):
            raise ValueError("Zero-coupon bond must have coupon_rate equal to 0.")
        origin = self.dated_date or self.issue_date
        if self.maturity_date <= origin:
            raise ValueError("maturity_date must be strictly after issue/dated date.")
        self.currency = self.currency.strip().upper()
        return self


class PricingCalculateRequest(BaseModel):
    """Request payload for bond pricing or YTM solving."""

    bond_id: uuid.UUID | None = None
    bond: InlineBondInput | None = None
    market_data_id: uuid.UUID | None = None
    settlement_date: date
    input_mode: Literal["YIELD_TO_PRICE", "PRICE_TO_YTM"] = "YIELD_TO_PRICE"
    market_yield: StrictDecimal | None = None
    target_clean_price: StrictDecimal | None = None
    compounding_convention: CompoundingConvention = CompoundingConvention.PERIODIC
    persist: bool = False

    @model_validator(mode="after")
    def validate_inputs(self) -> "PricingCalculateRequest":
        if self.bond_id is None and self.bond is None:
            raise ValueError("Provide either bond_id (saved bond) or inline bond specification.")
        if self.bond_id is not None and self.bond is not None:
            raise ValueError("Provide either bond_id or inline bond, not both.")
        if self.input_mode == "YIELD_TO_PRICE" and self.market_yield is None:
            raise ValueError("market_yield is required when input_mode is YIELD_TO_PRICE.")
        if self.input_mode == "PRICE_TO_YTM":
            if self.target_clean_price is None:
                raise ValueError(
                    "target_clean_price is required when input_mode is PRICE_TO_YTM."
                )
            if self.target_clean_price <= Decimal("0"):
                raise ValueError("target_clean_price must be strictly positive.")
        return self


class CashFlowItemResponse(BaseModel):
    """Single cash-flow schedule row serialized with decimal strings."""

    model_config = ConfigDict(from_attributes=True)

    period_index: int
    accrual_start_date: date
    payment_date: date
    day_count_fraction: StrictFractionDecimal
    coupon_amount: StrictDecimal
    principal_amount: StrictDecimal
    total_cash_flow: StrictDecimal
    time_to_payment_years: StrictFractionDecimal
    discount_factor: StrictFractionDecimal
    present_value: StrictDecimal
    is_stub: bool


class YieldShiftPointResponse(BaseModel):
    """Single yield-shift sensitivity scenario point."""

    shift_bps: int
    shifted_yield: StrictDecimal
    dirty_price: StrictDecimal
    clean_price: StrictDecimal
    dirty_price_change: StrictDecimal
    taylor_approx_change: StrictDecimal


class PricingCalculationResponse(BaseModel):
    """Full pricing breakdown returned by POST /api/v1/pricing/calculate."""

    request_id: uuid.UUID | None = None
    result_id: uuid.UUID | None = None
    persisted: bool
    bond_id: uuid.UUID | None = None
    bond_identifier: str
    currency: str
    settlement_date: date
    input_mode: Literal["YIELD_TO_PRICE", "PRICE_TO_YTM"]
    compounding_convention: CompoundingConvention
    compounding_frequency: int | None
    dirty_price: StrictDecimal
    clean_price: StrictDecimal
    accrued_interest: StrictDecimal
    ytm: StrictDecimal
    macaulay_duration: StrictDecimal
    modified_duration: StrictDecimal
    convexity: StrictDecimal
    dv01: StrictDecimal
    cash_flows: list[CashFlowItemResponse]
    sensitivity_profile: list[YieldShiftPointResponse]
    computation_time_us: int
    schedule_convention_note: str


class PricingHistoryItemResponse(BaseModel):
    """Summary item for persisted pricing history."""

    request_id: uuid.UUID
    result_id: uuid.UUID
    bond_id: uuid.UUID | None
    bond_identifier: str
    settlement_date: date
    input_mode: str
    compounding_convention: str
    dirty_price: StrictDecimal
    clean_price: StrictDecimal
    accrued_interest: StrictDecimal
    ytm: StrictDecimal
    macaulay_duration: StrictDecimal
    modified_duration: StrictDecimal
    convexity: StrictDecimal
    dv01: StrictDecimal
    computation_time_us: int
    created_at: datetime


class PricingHistoryListResponse(BaseModel):
    """List of persisted pricing runs."""

    items: list[PricingHistoryItemResponse]
    total: int


class CashFlowScheduleResponse(BaseModel):
    """Cash-flow schedule rows for a persisted pricing result."""

    pricing_result_id: uuid.UUID
    items: list[CashFlowItemResponse]
