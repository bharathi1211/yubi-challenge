"""Duration, convexity, DV01, and yield-shift price sensitivity calculations."""

from decimal import Decimal, localcontext

from app.engine.decimal_math import INTERNAL_PRECISION
from app.engine.pricing import ScheduleRow, price_schedule_dirty
from app.engine.types import CashFlowItem, YieldShiftPoint

ONE_BP = Decimal("0.0001")


def compute_risk_metrics(
    *,
    schedule_rows: list[ScheduleRow],
    market_yield: Decimal,
    dirty_price: Decimal,
    cash_flows: list[CashFlowItem],
    comp_freq: int | None,
) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Compute (macaulay_duration, modified_duration, convexity, dv01) in Decimal."""
    if dirty_price <= Decimal("0"):
        raise ValueError("dirty_price must be positive to compute duration and convexity.")

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION

        weighted_time = Decimal("0")
        conv_sum = Decimal("0")

        if comp_freq is None:
            for cf in cash_flows:
                t = cf.time_to_payment_years
                weighted_time += t * cf.present_value
                conv_sum += (t * t) * cf.present_value

            macaulay = weighted_time / dirty_price
            modified = macaulay
            convexity = conv_sum / dirty_price
        else:
            m = Decimal(comp_freq)
            denom = Decimal("1") + market_yield / m
            for cf in cash_flows:
                t = cf.time_to_payment_years
                weighted_time += t * cf.present_value
                conv_sum += t * (t + Decimal("1") / m) * cf.present_value

            macaulay = weighted_time / dirty_price
            modified = macaulay / denom
            convexity = conv_sum / (dirty_price * denom * denom)

        up_dirty = price_schedule_dirty(schedule_rows, market_yield + ONE_BP, comp_freq)
        can_step_down = (
            comp_freq is None
            or (Decimal("1") + (market_yield - ONE_BP) / Decimal(comp_freq)) > Decimal("0")
        )
        if can_step_down:
            down_dirty = price_schedule_dirty(schedule_rows, market_yield - ONE_BP, comp_freq)
            dv01 = (down_dirty - up_dirty) / Decimal("2")
        else:
            dv01 = dirty_price - up_dirty

        return macaulay, modified, convexity, dv01


def compute_yield_sensitivity_grid(
    *,
    schedule_rows: list[ScheduleRow],
    accrued_interest: Decimal,
    base_yield: Decimal,
    base_dirty_price: Decimal,
    modified_duration: Decimal,
    convexity: Decimal,
    comp_freq: int | None,
    shift_bps_grid: tuple[int, ...],
) -> list[YieldShiftPoint]:
    """Reprice precomputed schedule across parallel yield shifts."""
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        points: list[YieldShiftPoint] = []
        for bps in shift_bps_grid:
            dy = Decimal(bps) * ONE_BP
            shifted_y = base_yield + dy
            if comp_freq is not None and (Decimal("1") + shifted_y / Decimal(comp_freq)) <= Decimal("0"):
                continue
            s_dirty = price_schedule_dirty(schedule_rows, shifted_y, comp_freq)
            s_clean = s_dirty - accrued_interest
            exact_change = s_dirty - base_dirty_price
            taylor_change = base_dirty_price * (
                -modified_duration * dy + Decimal("0.5") * convexity * dy * dy
            )
            points.append(
                YieldShiftPoint(
                    shift_bps=bps,
                    shifted_yield=shifted_y,
                    dirty_price=s_dirty,
                    clean_price=s_clean,
                    dirty_price_change=exact_change,
                    taylor_approx_change=taylor_change,
                )
            )
        return points
