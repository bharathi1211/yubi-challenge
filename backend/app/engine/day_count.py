"""Day-count fraction calculations for fixed-income instruments.

Supported conventions:
- ACT/ACT_ICMA: Period-based actual/actual (requires reference period + frequency,
  with backward notional-period decomposition if called standalone).
- ACT/ACT_ISDA: Calendar-year split into 365/366-day denominators.
- ACT/360: Actual elapsed days divided by 360.
- ACT/365: Actual elapsed days divided by 365.
- US_30/360: SIFMA/ISDA 30/360 US Bond Basis (with February EOM adjustments).
- 30E/360: Eurobond 30E/360 (both D1=31->30 and D2=31->30).
"""

import calendar
from datetime import date
from decimal import Decimal, localcontext

from app.engine.conventions import DayCountConvention
from app.engine.decimal_math import INTERNAL_PRECISION


def _is_last_day_of_feb(d: date) -> bool:
    return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]


def _subtract_months_eom(anchor: date, months: int, preserve_eom: bool) -> date:
    """Step backward by `months` from anchor preserving end-of-month if flagged."""
    total_months = anchor.year * 12 + (anchor.month - 1) - months
    year = total_months // 12
    month = (total_months % 12) + 1
    last_day = calendar.monthrange(year, month)[1]
    day = last_day if preserve_eom else min(anchor.day, last_day)
    return date(year, month, day)


def _act_act_isda(start: date, end: date) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        total = Decimal("0")
        cursor = start
        while cursor.year < end.year:
            next_year_start = date(cursor.year + 1, 1, 1)
            days_in_segment = Decimal((next_year_start - cursor).days)
            denom = Decimal(366 if calendar.isleap(cursor.year) else 365)
            total += days_in_segment / denom
            cursor = next_year_start
        remaining_days = Decimal((end - cursor).days)
        denom = Decimal(366 if calendar.isleap(cursor.year) else 365)
        total += remaining_days / denom
        return total


def _us_30_360(start: date, end: date) -> Decimal:
    d1, m1, y1 = start.day, start.month, start.year
    d2, m2, y2 = end.day, end.month, end.year

    if _is_last_day_of_feb(start) and _is_last_day_of_feb(end):
        d2 = 30
    if _is_last_day_of_feb(start):
        d1 = 30
    if d2 == 31 and d1 in (30, 31):
        d2 = 30
    if d1 == 31:
        d1 = 30

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        numerator = Decimal(360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1))
        return numerator / Decimal(360)


def _e_30_360(start: date, end: date) -> Decimal:
    d1 = 30 if start.day == 31 else start.day
    d2 = 30 if end.day == 31 else end.day
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        numerator = Decimal(
            360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)
        )
        return numerator / Decimal(360)


def _act_act_icma_single_period(
    start: date,
    end: date,
    ref_start: date,
    ref_end: date,
    frequency_per_year: int,
) -> Decimal:
    if ref_end <= ref_start:
        raise ValueError("ICMA reference period end must be after start.")
    if frequency_per_year <= 0:
        raise ValueError("ICMA frequency_per_year must be positive.")
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        actual_days = Decimal((end - start).days)
        ref_days = Decimal((ref_end - ref_start).days)
        return actual_days / (Decimal(frequency_per_year) * ref_days)


def _act_act_icma_decomposed(
    start: date,
    end: date,
    frequency_per_year: int,
) -> Decimal:
    """Decompose an arbitrary interval backward from `end` into notional ICMA periods."""
    if frequency_per_year <= 0:
        raise ValueError("ICMA frequency_per_year must be positive.")
    period_months = 12 // frequency_per_year
    preserve_eom = end.day == calendar.monthrange(end.year, end.month)[1]

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        total = Decimal("0")
        curr_end = end
        step = 1
        while curr_end > start:
            curr_start = _subtract_months_eom(end, step * period_months, preserve_eom)
            seg_start = max(curr_start, start)
            total += _act_act_icma_single_period(
                seg_start,
                curr_end,
                curr_start,
                curr_end,
                frequency_per_year,
            )
            curr_end = seg_start
            step += 1
        return total


def year_fraction(
    start: date,
    end: date,
    convention: DayCountConvention,
    *,
    ref_start: date | None = None,
    ref_end: date | None = None,
    frequency_per_year: int | None = None,
) -> Decimal:
    """Calculate the year fraction between `start` and `end` under `convention`."""
    if end < start:
        raise ValueError(f"end date ({end}) cannot precede start date ({start}).")
    if end == start:
        return Decimal("0")

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION

        if convention == DayCountConvention.ACT_360:
            return Decimal((end - start).days) / Decimal(360)

        if convention == DayCountConvention.ACT_365:
            return Decimal((end - start).days) / Decimal(365)

        if convention == DayCountConvention.ACT_ACT_ISDA:
            return _act_act_isda(start, end)

        if convention == DayCountConvention.US_30_360:
            return _us_30_360(start, end)

        if convention == DayCountConvention.E_30_360:
            return _e_30_360(start, end)

        if convention == DayCountConvention.ACT_ACT_ICMA:
            freq = frequency_per_year if (frequency_per_year and frequency_per_year > 0) else 1
            if ref_start is not None and ref_end is not None:
                # If the interval exceeds the notional reference period (e.g. long stub),
                # decompose cleanly backward from `end`.
                if start < ref_start or end > ref_end:
                    return _act_act_icma_decomposed(start, end, freq)
                return _act_act_icma_single_period(start, end, ref_start, ref_end, freq)
            return _act_act_icma_decomposed(start, end, freq)

    raise ValueError(f"Unsupported day-count convention: {convention!r}")
