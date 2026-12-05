"""Pydantic schemas for bond CRUD endpoints."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.conventions import CouponFrequency, DayCountConvention, MarketDataSource
from app.schemas.common import StrictDecimal


class BondBase(BaseModel):
    """Shared bond term-sheet fields."""

    isin_or_code: str = Field(..., min_length=1, max_length=32)
    issuer: str = Field(..., min_length=1, max_length=160)
    face_value: StrictDecimal
    coupon_rate: StrictDecimal
    issue_date: date
    dated_date: date | None = None
    first_coupon_date: date | None = None
    maturity_date: date
    coupon_frequency: CouponFrequency
    day_count_convention: DayCountConvention
    currency: str = Field(default="INR", min_length=3, max_length=3)
    default_market_yield: StrictDecimal | None = None
    data_origin: MarketDataSource = MarketDataSource.ACTUAL

    @model_validator(mode="after")
    def validate_terms(self) -> "BondBase":
        self.isin_or_code = self.isin_or_code.strip()
        self.issuer = self.issuer.strip()
        self.currency = self.currency.strip().upper()

        if self.face_value <= Decimal("0"):
            raise ValueError("face_value must be strictly positive.")
        if self.coupon_rate < Decimal("0"):
            raise ValueError("coupon_rate cannot be negative.")
        if self.coupon_frequency == CouponFrequency.ZERO and self.coupon_rate != Decimal("0"):
            raise ValueError("Zero-coupon bond must have coupon_rate equal to 0.")
        origin = self.dated_date or self.issue_date
        if self.maturity_date <= origin:
            raise ValueError("maturity_date must be strictly after issue/dated date.")
        if self.dated_date is not None and self.dated_date < self.issue_date:
            raise ValueError("dated_date cannot precede issue_date.")
        if self.first_coupon_date is not None and not (
            origin < self.first_coupon_date <= self.maturity_date
        ):
            raise ValueError("first_coupon_date must lie in (issue/dated_date, maturity_date].")
        return self


class BondCreate(BondBase):
    """Payload to create a new bond record."""


class BondUpdate(BaseModel):
    """Payload to update an existing bond record."""

    isin_or_code: str | None = Field(default=None, min_length=1, max_length=32)
    issuer: str | None = Field(default=None, min_length=1, max_length=160)
    face_value: StrictDecimal | None = None
    coupon_rate: StrictDecimal | None = None
    issue_date: date | None = None
    dated_date: date | None = None
    first_coupon_date: date | None = None
    maturity_date: date | None = None
    coupon_frequency: CouponFrequency | None = None
    day_count_convention: DayCountConvention | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    default_market_yield: StrictDecimal | None = None
    data_origin: MarketDataSource | None = None


class BondResponse(BondBase):
    """Serialized bond record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class BondListResponse(BaseModel):
    """Paginated/filtered bond listing."""

    items: list[BondResponse]
    total: int
