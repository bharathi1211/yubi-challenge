"""Property-based financial invariant tests using Hypothesis."""

from datetime import date, timedelta
from decimal import Decimal, localcontext

from app.engine.conventions import (
    CompoundingConvention,
    CouponFrequency,
    DayCountConvention,
    ElasticityModelType,
)
from app.engine.decimal_math import INTERNAL_PRECISION
from app.engine.elasticity import evaluate_demand_elasticity
from app.engine.pricing import build_pricing_output
from app.engine.schedule import generate_schedule
from app.engine.types import BondSpec
from app.engine.ytm import solve_ytm
from hypothesis import given, settings
from hypothesis import strategies as st


@st.composite
def valid_bond_and_settlement(draw: st.DrawFn) -> tuple[BondSpec, date, Decimal]:
    issue = draw(st.dates(min_value=date(2020, 1, 1), max_value=date(2028, 12, 31)))
    tenor_days = draw(st.integers(min_value=180, max_value=365 * 15))
    maturity = issue + timedelta(days=tenor_days)
    settle_offset = draw(st.integers(min_value=0, max_value=tenor_days - 1))
    settle = issue + timedelta(days=settle_offset)

    freq = draw(st.sampled_from(list(CouponFrequency)))
    conv = draw(st.sampled_from(list(DayCountConvention)))
    face = Decimal(draw(st.integers(min_value=100, max_value=100000)))
    if freq == CouponFrequency.ZERO:
        coupon = Decimal("0")
    else:
        coupon = Decimal(draw(st.integers(min_value=0, max_value=1500))) / Decimal("10000")

    y = Decimal(draw(st.integers(min_value=-200, max_value=2000))) / Decimal("10000")

    bond = BondSpec(
        isin_or_code="HYP-BOND",
        issuer="Hypothesis Issuer",
        face_value=face,
        coupon_rate=coupon,
        issue_date=issue,
        maturity_date=maturity,
        coupon_frequency=freq,
        day_count_convention=conv,
    )
    return bond, settle, y


@settings(max_examples=60, deadline=None)
@given(data=valid_bond_and_settlement())
def test_invariant_dirty_equals_clean_plus_accrued_and_determinism(
    data: tuple[BondSpec, date, Decimal],
) -> None:
    bond, settle, y = data
    out1 = build_pricing_output(bond, settle, y, CompoundingConvention.PERIODIC)
    out2 = build_pricing_output(bond, settle, y, CompoundingConvention.PERIODIC)

    # Determinism: bit-for-bit identical outputs
    assert out1 == out2

    # Dirty = Clean + Accrued (exact at internal Decimal34 precision)
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        assert abs(out1.dirty_price - (out1.clean_price + out1.accrued_interest)) <= Decimal("1e-28")

    # Zero-coupon bond has no intermediate coupons and zero accrued interest
    if bond.coupon_frequency == CouponFrequency.ZERO:
        assert len(out1.cash_flows) == 1
        assert out1.accrued_interest == Decimal("0")
        assert out1.cash_flows[0].coupon_amount == Decimal("0")

    # Chronological strictly increasing payment dates > settlement
    dates = [cf.payment_date for cf in out1.cash_flows]
    assert all(d > settle for d in dates)
    assert dates == sorted(dates)
    assert len(dates) == len(set(dates))


@settings(max_examples=50, deadline=None)
@given(
    data=valid_bond_and_settlement(),
    dy_bps=st.integers(min_value=5, max_value=300),
)
def test_invariant_yield_monotonicity_and_ytm_roundtrip(
    data: tuple[BondSpec, date, Decimal],
    dy_bps: int,
) -> None:
    bond, settle, y = data
    y_higher = y + Decimal(dy_bps) * Decimal("0.0001")

    low_y_out = build_pricing_output(bond, settle, y, CompoundingConvention.PERIODIC)
    high_y_out = build_pricing_output(bond, settle, y_higher, CompoundingConvention.PERIODIC)

    # Higher yield strictly decreases dirty price for positive future cash flows
    assert high_y_out.dirty_price < low_y_out.dirty_price

    # YTM solver recovers input yield from clean price
    solved_y = solve_ytm(bond, settle, low_y_out.clean_price, is_clean_price=True)
    assert abs(solved_y - y) < Decimal("1e-8")


@settings(max_examples=40, deadline=None)
@given(
    freq=st.sampled_from([f for f in CouponFrequency if f != CouponFrequency.ZERO]),
    days=st.integers(min_value=60, max_value=365 * 10),
)
def test_invariant_schedule_chronological_and_contiguous(
    freq: CouponFrequency,
    days: int,
) -> None:
    issue = date(2024, 1, 15)
    maturity = issue + timedelta(days=days)
    bond = BondSpec(
        isin_or_code="HYP-SCHED",
        issuer="Schedule Test",
        face_value=Decimal("1000"),
        coupon_rate=Decimal("0.05"),
        issue_date=issue,
        maturity_date=maturity,
        coupon_frequency=freq,
        day_count_convention=DayCountConvention.ACT_ACT_ICMA,
    )
    periods = generate_schedule(bond)
    assert len(periods) >= 1
    assert periods[0].accrual_start == issue
    assert periods[-1].payment_date == maturity
    for i in range(len(periods) - 1):
        assert periods[i].accrual_end == periods[i + 1].accrual_start
        assert periods[i].payment_date < periods[i + 1].payment_date


@settings(max_examples=40, deadline=None)
@given(
    p0=st.decimals(min_value="10", max_value="100000", places=2),
    q0=st.decimals(min_value="10", max_value="100000", places=2),
    ed=st.decimals(min_value="-5", max_value="-0.05", places=2),
)
def test_invariant_negative_elasticity_monotone_demand(
    p0: Decimal,
    q0: Decimal,
    ed: Decimal,
) -> None:
    out = evaluate_demand_elasticity(
        model_type=ElasticityModelType.ISOELASTIC,
        baseline_price=p0,
        baseline_quantity=q0,
        elasticity_coefficient=ed,
        shock_pcts=(Decimal("-5"), Decimal("0"), Decimal("5")),
    )
    q_down, q_base, q_up = [pt.estimated_quantity for pt in out.scenarios]
    assert q_down > q_base > q_up
