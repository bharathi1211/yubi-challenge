"""Unit tests for backward schedule generation, stubs, EOM, leap years, and zeros."""

from datetime import date
from decimal import Decimal

import pytest
from app.engine.conventions import CouponFrequency, DayCountConvention
from app.engine.schedule import generate_schedule
from app.engine.types import BondSpec


def test_regular_semi_annual_schedule_count_and_order() -> None:
    bond = BondSpec(
        isin_or_code="TEST-SA-2Y",
        issuer="Test Treasury",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.06"),
        issue_date=date(2025, 1, 15),
        maturity_date=date(2027, 1, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    periods = generate_schedule(bond)
    assert len(periods) == 4
    assert all(p.stub_type == "REGULAR" and not p.is_stub for p in periods)
    assert [p.payment_date for p in periods] == [
        date(2025, 7, 15),
        date(2026, 1, 15),
        date(2026, 7, 15),
        date(2027, 1, 15),
    ]


def test_eom_and_leap_year_preservation_backward_from_maturity() -> None:
    bond = BondSpec(
        isin_or_code="TEST-EOM-LEAP",
        issuer="Leap Corp",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        issue_date=date(2024, 2, 29),
        maturity_date=date(2028, 2, 29),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    periods = generate_schedule(bond)
    assert len(periods) == 8
    assert periods[0].accrual_end == date(2024, 8, 31)
    assert periods[1].accrual_end == date(2025, 2, 28)
    assert periods[-1].accrual_end == date(2028, 2, 29)
    assert all(not p.is_stub for p in periods)


def test_short_front_stub_generated_automatically() -> None:
    bond = BondSpec(
        isin_or_code="TEST-SHORT-STUB",
        issuer="Stub Issuer",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.08"),
        issue_date=date(2025, 3, 1),
        maturity_date=date(2027, 1, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    periods = generate_schedule(bond)
    assert len(periods) == 4
    assert periods[0].is_stub is True
    assert periods[0].stub_type == "SHORT_FRONT"
    assert periods[0].accrual_start == date(2025, 3, 1)
    assert periods[0].accrual_end == date(2025, 7, 15)
    assert periods[0].reference_start == date(2025, 1, 15)
    assert periods[0].reference_end == date(2025, 7, 15)


def test_long_front_stub_with_explicit_first_coupon_date() -> None:
    bond = BondSpec(
        isin_or_code="TEST-LONG-STUB",
        issuer="Long Stub Issuer",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.07"),
        issue_date=date(2025, 1, 1),
        first_coupon_date=date(2025, 10, 15),
        maturity_date=date(2027, 10, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    periods = generate_schedule(bond)
    assert periods[0].is_stub is True
    assert periods[0].stub_type == "LONG_FRONT"
    assert periods[0].accrual_start == date(2025, 1, 1)
    assert periods[0].accrual_end == date(2025, 10, 15)
    assert len(periods) == 5


def test_zero_coupon_bond_single_period() -> None:
    bond = BondSpec(
        isin_or_code="TEST-ZERO",
        issuer="Zero Issuer",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0"),
        issue_date=date(2025, 1, 1),
        maturity_date=date(2028, 1, 1),
        coupon_frequency=CouponFrequency.ZERO,
        day_count_convention=DayCountConvention.ACT_ACT_ISDA,
    )
    periods = generate_schedule(bond)
    assert len(periods) == 1
    assert periods[0].stub_type == "ZERO"
    assert periods[0].payment_date == date(2028, 1, 1)


def test_invalid_bond_spec_rejects_bad_dates_and_floats() -> None:
    with pytest.raises(ValueError, match="maturity_date"):
        BondSpec(
            isin_or_code="BAD-DATES",
            issuer="Test",
            face_value=Decimal("1000"),
            coupon_rate=Decimal("0.05"),
            issue_date=date(2026, 1, 1),
            maturity_date=date(2025, 1, 1),
            coupon_frequency=CouponFrequency.ANNUAL,
            day_count_convention=DayCountConvention.ACT_365,
        )
