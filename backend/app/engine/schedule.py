"""Deterministic coupon & principal schedule generation.

Rules implemented:
1. Schedules are generated backward from `maturity_date` to preserve coupon-period
   boundaries and end-of-month alignment.
2. When `(maturity_date - accrual_origin)` is not an exact multiple of the coupon
   interval, an explicit front stub (`SHORT_FRONT` or `LONG_FRONT` when
   `first_coupon_date` is provided) is created.
3. Payment dates are unadjusted (equal to `accrual_end`) in this baseline version.
4. Zero-coupon bonds produce exactly one period `[accrual_origin, maturity_date]`.
"""

import calendar
from datetime import date

from app.engine.conventions import CouponFrequency
from app.engine.types import BondSpec, CouponPeriod


def _is_eom(d: date) -> bool:
    return d.day == calendar.monthrange(d.year, d.month)[1]


def _step_months_backward(anchor: date, months_back: int, preserve_eom: bool) -> date:
    """Subtract `months_back` directly from `anchor` to avoid day-clamping drift."""
    total_months = anchor.year * 12 + (anchor.month - 1) - months_back
    year = total_months // 12
    month = (total_months % 12) + 1
    last_day = calendar.monthrange(year, month)[1]
    day = last_day if preserve_eom else min(anchor.day, last_day)
    return date(year, month, day)


def generate_schedule(bond: BondSpec) -> list[CouponPeriod]:
    """Generate chronologically ordered CouponPeriod objects for a BondSpec."""
    origin = bond.accrual_origin

    if bond.coupon_frequency == CouponFrequency.ZERO:
        return [
            CouponPeriod(
                period_index=1,
                accrual_start=origin,
                accrual_end=bond.maturity_date,
                payment_date=bond.maturity_date,
                reference_start=origin,
                reference_end=bond.maturity_date,
                is_stub=False,
                stub_type="ZERO",
            )
        ]

    freq = bond.frequency_per_year
    period_months = 12 // freq
    preserve_eom = _is_eom(bond.maturity_date)

    # Walk backward from maturity_date to build regular coupon boundaries.
    boundaries: list[date] = [bond.maturity_date]
    stop_target = bond.first_coupon_date if bond.first_coupon_date is not None else origin

    step = 1
    while True:
        candidate = _step_months_backward(
            bond.maturity_date, step * period_months, preserve_eom
        )
        if candidate <= stop_target:
            break
        boundaries.append(candidate)
        step += 1

    boundaries.reverse()  # Now strictly increasing; boundaries[-1] == maturity_date

    periods: list[CouponPeriod] = []

    if bond.first_coupon_date is not None:
        # Explicit first_coupon_date allows both SHORT_FRONT and LONG_FRONT stubs.
        if boundaries[0] != bond.first_coupon_date:
            # Ensure first_coupon_date aligns with backward coupon cycle unless it equals maturity
            if bond.first_coupon_date < boundaries[0]:
                boundaries.insert(0, bond.first_coupon_date)

        first_end = boundaries[0]
        notional_prev = _step_months_backward(first_end, period_months, preserve_eom)
        if origin == notional_prev:
            stub_type = "REGULAR"
            is_stub = False
        elif origin > notional_prev:
            stub_type = "SHORT_FRONT"
            is_stub = True
        else:
            stub_type = "LONG_FRONT"
            is_stub = True

        periods.append(
            CouponPeriod(
                period_index=1,
                accrual_start=origin,
                accrual_end=first_end,
                payment_date=first_end,
                reference_start=notional_prev,
                reference_end=first_end,
                is_stub=is_stub,
                stub_type=stub_type,
            )
        )
    else:
        first_end = boundaries[0]
        notional_prev = _step_months_backward(
            bond.maturity_date, step * period_months, preserve_eom
        )
        is_stub = notional_prev < origin
        periods.append(
            CouponPeriod(
                period_index=1,
                accrual_start=origin,
                accrual_end=first_end,
                payment_date=first_end,
                reference_start=notional_prev,
                reference_end=first_end,
                is_stub=is_stub,
                stub_type="SHORT_FRONT" if is_stub else "REGULAR",
            )
        )

    for idx in range(len(boundaries) - 1):
        start_d = boundaries[idx]
        end_d = boundaries[idx + 1]
        periods.append(
            CouponPeriod(
                period_index=len(periods) + 1,
                accrual_start=start_d,
                accrual_end=end_d,
                payment_date=end_d,
                reference_start=start_d,
                reference_end=end_d,
                is_stub=False,
                stub_type="REGULAR",
            )
        )

    return periods
