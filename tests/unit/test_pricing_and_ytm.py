"""Unit tests for bond pricing, accrued interest, clean/dirty price, and YTM solver."""

from datetime import date
from decimal import Decimal, localcontext

import pytest
from app.engine.conventions import CompoundingConvention, CouponFrequency, DayCountConvention
from app.engine.decimal_math import INTERNAL_PRECISION, to_decimal
from app.engine.pricing import build_pricing_output
from app.engine.types import BondSpec
from app.engine.ytm import solve_ytm


def _sample_par_bond() -> BondSpec:
    return BondSpec(
        isin_or_code="PAR-BOND-2030",
        issuer="Sovereign Test",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.08"),
        issue_date=date(2025, 1, 15),
        maturity_date=date(2030, 1, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )


def test_par_bond_prices_at_face_on_coupon_date() -> None:
    bond = _sample_par_bond()
    out = build_pricing_output(
        bond=bond,
        settlement_date=date(2026, 1, 15),  # Exact coupon date
        market_yield=Decimal("0.08"),
        compounding=CompoundingConvention.PERIODIC,
    )
    assert out.accrued_interest == Decimal("0")
    assert abs(out.dirty_price - Decimal("1000")) < Decimal("1e-20")
    assert abs(out.clean_price - Decimal("1000")) < Decimal("1e-20")


def test_settlement_between_coupons_dirty_equals_clean_plus_accrued() -> None:
    bond = _sample_par_bond()
    out = build_pricing_output(
        bond=bond,
        settlement_date=date(2026, 4, 15),
        market_yield=Decimal("0.0725"),
        compounding=CompoundingConvention.PERIODIC,
    )
    assert out.accrued_interest > Decimal("0")
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        assert out.dirty_price == out.clean_price + out.accrued_interest


def test_zero_coupon_bond_configurable_compounding() -> None:
    bond = BondSpec(
        isin_or_code="ZERO-3Y",
        issuer="Zero Test",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0"),
        issue_date=date(2025, 1, 1),
        maturity_date=date(2028, 1, 1),
        coupon_frequency=CouponFrequency.ZERO,
        day_count_convention=DayCountConvention.US_30_360,
    )
    out_annual = build_pricing_output(
        bond, date(2025, 1, 1), Decimal("0.05"), CompoundingConvention.ANNUAL
    )
    out_semi = build_pricing_output(
        bond, date(2025, 1, 1), Decimal("0.05"), CompoundingConvention.SEMI_ANNUAL
    )
    out_cont = build_pricing_output(
        bond, date(2025, 1, 1), Decimal("0.05"), CompoundingConvention.CONTINUOUS
    )
    assert len(out_annual.cash_flows) == 1
    assert out_annual.cash_flows[0].coupon_amount == Decimal("0")
    assert out_annual.accrued_interest == Decimal("0")
    # Higher compounding frequency at same nominal rate -> lower PV
    assert out_annual.dirty_price > out_semi.dirty_price > out_cont.dirty_price


def test_negative_yield_supported_within_domain() -> None:
    bond = _sample_par_bond()
    out = build_pricing_output(
        bond=bond,
        settlement_date=date(2026, 1, 15),
        market_yield=Decimal("-0.015"),
        compounding=CompoundingConvention.PERIODIC,
    )
    assert out.dirty_price > Decimal("1000")

    with pytest.raises(ValueError, match="must be positive"):
        build_pricing_output(
            bond=bond,
            settlement_date=date(2026, 1, 15),
            market_yield=Decimal("-2.5"),  # y <= -m (-2) is invalid for semi-annual
            compounding=CompoundingConvention.PERIODIC,
        )


def test_ytm_solver_round_trip_clean_and_dirty() -> None:
    bond = _sample_par_bond()
    settle = date(2026, 3, 20)
    expected_y = Decimal("0.0912345")
    priced = build_pricing_output(bond, settle, expected_y, CompoundingConvention.PERIODIC)

    solved_from_clean = solve_ytm(
        bond, settle, priced.clean_price, is_clean_price=True
    )
    solved_from_dirty = solve_ytm(
        bond, settle, priced.dirty_price, is_clean_price=False
    )
    assert abs(solved_from_clean - expected_y) < Decimal("1e-10")
    assert abs(solved_from_dirty - expected_y) < Decimal("1e-10")


def test_to_decimal_rejects_binary_float() -> None:
    with pytest.raises(TypeError, match="binary float"):
        to_decimal(0.075, "coupon_rate")
