"""Pure Decimal bond pricing, accrued interest, and discount factor calculations."""

from datetime import date
from decimal import Decimal, localcontext

from app.engine.conventions import CompoundingConvention, CouponFrequency
from app.engine.day_count import year_fraction
from app.engine.decimal_math import INTERNAL_PRECISION, d_exp, d_ln, d_pow
from app.engine.schedule import generate_schedule
from app.engine.types import (
    COMPOUNDING_MAP,
    BondSpec,
    CashFlowItem,
    CouponPeriod,
    PricingOutput,
    YieldShiftPoint,
)

ScheduleRow = tuple[CouponPeriod, Decimal, Decimal, Decimal, Decimal]


def resolve_compounding_frequency(
    bond: BondSpec,
    compounding: CompoundingConvention,
) -> int | None:
    """Resolve effective annual compounding frequency (None = continuous)."""
    if compounding == CompoundingConvention.PERIODIC:
        if bond.coupon_frequency == CouponFrequency.ZERO:
            return 2
        return bond.frequency_per_year
    return COMPOUNDING_MAP[compounding]


def validate_yield_domain(market_yield: Decimal, comp_freq: int | None) -> None:
    """Ensure 1 + y/m > 0 for periodic compounding."""
    if comp_freq is not None:
        base = Decimal("1") + market_yield / Decimal(comp_freq)
        if base <= Decimal("0"):
            raise ValueError(
                f"Yield {market_yield} is invalid for compounding frequency {comp_freq}: "
                f"1 + y/m must be positive."
            )


def discount_factor(
    market_yield: Decimal,
    time_years: Decimal,
    comp_freq: int | None,
) -> Decimal:
    """Compute discount factor DF(t) purely in Decimal."""
    if time_years < Decimal("0"):
        raise ValueError("time_years cannot be negative.")
    if time_years == Decimal("0"):
        return Decimal("1")

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        if comp_freq is None:
            return d_exp(-market_yield * time_years)
        base = Decimal("1") + market_yield / Decimal(comp_freq)
        if base <= Decimal("0"):
            raise ValueError(f"1 + y/m must remain positive, got {base}.")
        exponent = -Decimal(comp_freq) * time_years
        return d_pow(base, exponent)


def _period_dcf(bond: BondSpec, period: CouponPeriod, start: date, end: date) -> Decimal:
    freq = bond.frequency_per_year if bond.frequency_per_year > 0 else 1
    return year_fraction(
        start,
        end,
        bond.day_count_convention,
        ref_start=period.reference_start,
        ref_end=period.reference_end,
        frequency_per_year=freq,
    )


def compute_accrued_and_schedule(
    bond: BondSpec,
    settlement_date: date,
) -> tuple[Decimal, list[ScheduleRow]]:
    """Compute accrued interest and un-discounted future cash-flow rows."""
    if settlement_date < bond.accrual_origin:
        raise ValueError(
            f"settlement_date ({settlement_date}) cannot precede bond issue/dated date "
            f"({bond.accrual_origin})."
        )
    if settlement_date >= bond.maturity_date:
        raise ValueError(
            f"settlement_date ({settlement_date}) must precede maturity_date ({bond.maturity_date})."
        )

    periods = generate_schedule(bond)
    future_periods = [p for p in periods if p.payment_date > settlement_date]
    if not future_periods:
        raise ValueError("No future cash flows remain after settlement_date.")

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION

        current_period = future_periods[0]
        if (
            bond.coupon_frequency == CouponFrequency.ZERO
            or settlement_date <= current_period.accrual_start
        ):
            accrued_interest = Decimal("0")
        else:
            accrued_dcf = _period_dcf(
                bond, current_period, current_period.accrual_start, settlement_date
            )
            accrued_interest = bond.face_value * bond.coupon_rate * accrued_dcf

        rows: list[ScheduleRow] = []
        cumulative_years = Decimal("0")

        for idx, period in enumerate(future_periods):
            full_period_dcf = _period_dcf(
                bond, period, period.accrual_start, period.accrual_end
            )

            if idx == 0:
                if bond.coupon_frequency == CouponFrequency.ZERO:
                    rem_dcf = year_fraction(
                        settlement_date,
                        period.payment_date,
                        bond.day_count_convention,
                        ref_start=bond.accrual_origin,
                        ref_end=bond.maturity_date,
                        frequency_per_year=1,
                    )
                else:
                    rem_start = max(settlement_date, period.accrual_start)
                    rem_dcf = _period_dcf(bond, period, rem_start, period.accrual_end)
                cumulative_years = rem_dcf
            else:
                cumulative_years += full_period_dcf

            coupon_amt = (
                Decimal("0")
                if bond.coupon_frequency == CouponFrequency.ZERO
                else bond.face_value * bond.coupon_rate * full_period_dcf
            )
            principal_amt = (
                bond.face_value if period.payment_date == bond.maturity_date else Decimal("0")
            )

            rows.append(
                (period, full_period_dcf, coupon_amt, principal_amt, cumulative_years)
            )

        return accrued_interest, rows


def price_schedule_dirty(
    schedule_rows: list[ScheduleRow],
    market_yield: Decimal,
    comp_freq: int | None,
) -> Decimal:
    """Fast pure-Decimal dirty-price evaluation reusing precomputed schedule & ln(1+y/m)."""
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        if comp_freq is None:
            rate_factor = -market_yield
        else:
            m = Decimal(comp_freq)
            base = Decimal("1") + market_yield / m
            if base <= Decimal("0"):
                raise ValueError(f"1 + y/m must remain positive, got {base}.")
            rate_factor = Decimal("0") if base == Decimal("1") else -m * d_ln(base)

        dirty_price = Decimal("0")
        for _, _, coupon_amt, principal_amt, t_years in schedule_rows:
            total_cf = coupon_amt + principal_amt
            df = (
                Decimal("1")
                if t_years == Decimal("0") or rate_factor == Decimal("0")
                else d_exp(rate_factor * t_years)
            )
            dirty_price += total_cf * df
        return dirty_price


def price_from_yield_raw(
    bond: BondSpec,
    settlement_date: date,
    market_yield: Decimal,
    compounding: CompoundingConvention = CompoundingConvention.PERIODIC,
) -> tuple[Decimal, Decimal, Decimal, list[CashFlowItem], int | None]:
    """Calculate dirty price, clean price, accrued interest, and valued cash flows."""
    comp_freq = resolve_compounding_frequency(bond, compounding)
    validate_yield_domain(market_yield, comp_freq)
    accrued_interest, schedule_rows = compute_accrued_and_schedule(bond, settlement_date)

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        if comp_freq is None:
            rate_factor = -market_yield
        else:
            m = Decimal(comp_freq)
            base = Decimal("1") + market_yield / m
            rate_factor = Decimal("0") if base == Decimal("1") else -m * d_ln(base)

        dirty_price = Decimal("0")
        cash_flows: list[CashFlowItem] = []

        for period, full_dcf, coupon_amt, principal_amt, t_years in schedule_rows:
            total_cf = coupon_amt + principal_amt
            df = (
                Decimal("1")
                if t_years == Decimal("0") or rate_factor == Decimal("0")
                else d_exp(rate_factor * t_years)
            )
            pv = total_cf * df
            dirty_price += pv
            cash_flows.append(
                CashFlowItem(
                    period_index=period.period_index,
                    accrual_start_date=period.accrual_start,
                    payment_date=period.payment_date,
                    day_count_fraction=full_dcf,
                    coupon_amount=coupon_amt,
                    principal_amount=principal_amt,
                    total_cash_flow=total_cf,
                    time_to_payment_years=t_years,
                    discount_factor=df,
                    present_value=pv,
                    is_stub=period.is_stub,
                )
            )

        clean_price = dirty_price - accrued_interest
        return dirty_price, clean_price, accrued_interest, cash_flows, comp_freq


def build_pricing_output(
    bond: BondSpec,
    settlement_date: date,
    market_yield: Decimal,
    compounding: CompoundingConvention = CompoundingConvention.PERIODIC,
    shift_bps_grid: tuple[int, ...] = (-200, -100, -50, -25, -1, 1, 25, 50, 100, 200),
) -> PricingOutput:
    """Compute complete pricing, cash flows, risk measures, and sensitivity profile."""
    from app.engine.risk import compute_risk_metrics, compute_yield_sensitivity_grid

    comp_freq = resolve_compounding_frequency(bond, compounding)
    validate_yield_domain(market_yield, comp_freq)
    accrued_interest, schedule_rows = compute_accrued_and_schedule(bond, settlement_date)

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        if comp_freq is None:
            rate_factor = -market_yield
        else:
            m = Decimal(comp_freq)
            base = Decimal("1") + market_yield / m
            rate_factor = Decimal("0") if base == Decimal("1") else -m * d_ln(base)

        dirty_price = Decimal("0")
        cash_flows: list[CashFlowItem] = []

        for period, full_dcf, coupon_amt, principal_amt, t_years in schedule_rows:
            total_cf = coupon_amt + principal_amt
            df = (
                Decimal("1")
                if t_years == Decimal("0") or rate_factor == Decimal("0")
                else d_exp(rate_factor * t_years)
            )
            pv = total_cf * df
            dirty_price += pv
            cash_flows.append(
                CashFlowItem(
                    period_index=period.period_index,
                    accrual_start_date=period.accrual_start,
                    payment_date=period.payment_date,
                    day_count_fraction=full_dcf,
                    coupon_amount=coupon_amt,
                    principal_amount=principal_amt,
                    total_cash_flow=total_cf,
                    time_to_payment_years=t_years,
                    discount_factor=df,
                    present_value=pv,
                    is_stub=period.is_stub,
                )
            )

        clean_price = dirty_price - accrued_interest

    macaulay_dur, modified_dur, convexity, dv01 = compute_risk_metrics(
        schedule_rows=schedule_rows,
        market_yield=market_yield,
        dirty_price=dirty_price,
        cash_flows=cash_flows,
        comp_freq=comp_freq,
    )
    sensitivity: list[YieldShiftPoint] = compute_yield_sensitivity_grid(
        schedule_rows=schedule_rows,
        accrued_interest=accrued_interest,
        base_yield=market_yield,
        base_dirty_price=dirty_price,
        modified_duration=modified_dur,
        convexity=convexity,
        comp_freq=comp_freq,
        shift_bps_grid=shift_bps_grid,
    )

    return PricingOutput(
        dirty_price=dirty_price,
        clean_price=clean_price,
        accrued_interest=accrued_interest,
        ytm=market_yield,
        compounding_convention=compounding,
        compounding_frequency=comp_freq,
        macaulay_duration=macaulay_dur,
        modified_duration=modified_dur,
        convexity=convexity,
        dv01=dv01,
        cash_flows=tuple(cash_flows),
        sensitivity_profile=tuple(sensitivity),
        schedule_convention_note=(
            "Coupon schedule generated backward from maturity with explicit front-stub "
            "support; payment dates are unadjusted."
        ),
    )
