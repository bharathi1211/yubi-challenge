"""Unit tests for duration, convexity, DV01, yield sensitivity, and demand elasticity."""

from datetime import date
from decimal import Decimal

import pytest
from app.engine.conventions import (
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    ElasticityModelType,
)
from app.engine.elasticity import evaluate_demand_elasticity
from app.engine.pricing import build_pricing_output
from app.engine.types import BondSpec


def test_zero_coupon_macaulay_duration_equals_maturity() -> None:
    bond = BondSpec(
        isin_or_code="ZERO-DUR",
        issuer="Duration Test",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0"),
        issue_date=date(2025, 1, 1),
        maturity_date=date(2030, 1, 1),
        coupon_frequency=CouponFrequency.ZERO,
        day_count_convention=DayCountConvention.US_30_360,
    )
    out = build_pricing_output(
        bond, date(2025, 1, 1), Decimal("0.06"), CompoundingConvention.CONTINUOUS
    )
    assert abs(out.macaulay_duration - Decimal("5")) < Decimal("1e-20")
    assert abs(out.modified_duration - Decimal("5")) < Decimal("1e-20")
    assert abs(out.convexity - Decimal("25")) < Decimal("1e-20")


def test_coupon_bond_duration_convexity_and_sensitivity_signs() -> None:
    bond = BondSpec(
        isin_or_code="COUPON-RISK",
        issuer="Risk Test",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.07"),
        issue_date=date(2025, 1, 15),
        maturity_date=date(2035, 1, 15),
        coupon_frequency=CouponFrequency.SEMI_ANNUAL,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    out = build_pricing_output(
        bond, date(2026, 1, 15), Decimal("0.075"), CompoundingConvention.PERIODIC
    )
    assert Decimal("0") < out.modified_duration < out.macaulay_duration < Decimal("9")
    assert out.convexity > Decimal("0")
    assert out.dv01 > Decimal("0")

    # Downward yield shock -> positive price change; upward shock -> negative price change
    neg_shock = next(p for p in out.sensitivity_profile if p.shift_bps == -100)
    pos_shock = next(p for p in out.sensitivity_profile if p.shift_bps == 100)
    assert neg_shock.dirty_price_change > Decimal("0")
    assert pos_shock.dirty_price_change < Decimal("0")


def test_elasticity_isoelastic_and_linear_models() -> None:
    iso = evaluate_demand_elasticity(
        model_type=ElasticityModelType.ISOELASTIC,
        baseline_price=Decimal("1000"),
        baseline_quantity=Decimal("10000"),
        elasticity_coefficient=Decimal("-1.5"),
    )
    base_pt = next(p for p in iso.scenarios if p.price_shock_pct == Decimal("0"))
    up_pt = next(p for p in iso.scenarios if p.price_shock_pct == Decimal("10"))
    assert base_pt.estimated_quantity == Decimal("10000")
    assert up_pt.estimated_quantity < Decimal("10000")
    assert up_pt.point_elasticity == Decimal("-1.5")

    lin = evaluate_demand_elasticity(
        model_type=ElasticityModelType.LINEAR,
        baseline_price=Decimal("1000"),
        baseline_quantity=Decimal("10000"),
        elasticity_coefficient=Decimal("-2"),
        shock_pcts=(Decimal("-10"), Decimal("0"), Decimal("60")),
    )
    # At +60% price with e_d = -2, linear qty = 10000 - 2*10*(600) = -2000 -> clamped to 0
    clamped_pt = next(p for p in lin.scenarios if p.price_shock_pct == Decimal("60"))
    assert clamped_pt.estimated_quantity == Decimal("0")

    with pytest.raises(ValueError, match="strictly positive"):
        evaluate_demand_elasticity(
            model_type=ElasticityModelType.ISOELASTIC,
            baseline_price=Decimal("0"),
            baseline_quantity=Decimal("100"),
            elasticity_coefficient=Decimal("-1"),
        )
