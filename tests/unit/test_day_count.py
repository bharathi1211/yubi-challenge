"""Unit tests for all six supported day-count conventions and edge cases."""

from datetime import date
from decimal import Decimal, localcontext

import pytest
from app.engine.conventions import DayCountConvention
from app.engine.day_count import year_fraction
from app.engine.decimal_math import INTERNAL_PRECISION


def test_act_360_and_act_365_exact_fractions() -> None:
    start = date(2025, 1, 15)
    end = date(2025, 7, 15)  # 181 days
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        assert year_fraction(start, end, DayCountConvention.ACT_360) == Decimal(181) / Decimal(360)
        assert year_fraction(start, end, DayCountConvention.ACT_365) == Decimal(181) / Decimal(365)


def test_act_act_isda_leap_year_boundary() -> None:
    # 2024 is a leap year (366 days), 2025 is non-leap (365 days)
    start = date(2024, 7, 1)
    end = date(2025, 7, 1)
    # 2024-07-01 to 2025-01-01 = 184 days in leap year 2024
    # 2025-01-01 to 2025-07-01 = 181 days in non-leap year 2025
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        expected = Decimal(184) / Decimal(366) + Decimal(181) / Decimal(365)
        assert year_fraction(start, end, DayCountConvention.ACT_ACT_ISDA) == expected


def test_act_act_icma_regular_and_partial_period() -> None:
    ref_start = date(2024, 1, 15)
    ref_end = date(2024, 7, 15)  # 182 days (includes 2024-02-29)
    # Full semi-annual period is exactly 1/2
    assert year_fraction(
        ref_start,
        ref_end,
        DayCountConvention.ACT_ACT_ICMA,
        ref_start=ref_start,
        ref_end=ref_end,
        frequency_per_year=2,
    ) == Decimal("0.5")

    # Partial accrual of 91 days inside 182-day semi-annual period = 0.25 years
    mid = date(2024, 4, 15)
    assert year_fraction(
        ref_start,
        mid,
        DayCountConvention.ACT_ACT_ICMA,
        ref_start=ref_start,
        ref_end=ref_end,
        frequency_per_year=2,
    ) == Decimal(91) / (Decimal(2) * Decimal(182))


def test_us_30_360_vs_30e_360_differences() -> None:
    # Jan 30 to Mar 31:
    # US 30/360: D1=30, D2=31 -> D1 in (30,31) so D2=30 -> (60 + 0)/360 = 60/360
    # 30E/360: D1=30, D2=31 -> D2=30 -> 60/360
    # Now Jan 15 to Mar 31:
    # US 30/360: D1=15, D2=31 -> D2 stays 31! -> (60 + 16)/360 = 76/360
    # 30E/360: D1=15, D2=31 -> D2 becomes 30! -> (60 + 15)/360 = 75/360
    start = date(2025, 1, 15)
    end = date(2025, 3, 31)
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        assert year_fraction(start, end, DayCountConvention.US_30_360) == Decimal(76) / Decimal(360)
        assert year_fraction(start, end, DayCountConvention.E_30_360) == Decimal(75) / Decimal(360)


def test_us_30_360_february_eom_rule() -> None:
    # Feb 28 (non-leap EOM) to Mar 31: US 30/360 sets D1=30 and since D1=30, D2=30 -> 30/360
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        assert year_fraction(
            date(2025, 2, 28), date(2025, 3, 31), DayCountConvention.US_30_360
        ) == Decimal(30) / Decimal(360)


def test_zero_length_and_invalid_date_order() -> None:
    d = date(2025, 6, 15)
    assert year_fraction(d, d, DayCountConvention.ACT_365) == Decimal("0")
    with pytest.raises(ValueError, match="cannot precede"):
        year_fraction(date(2025, 6, 16), d, DayCountConvention.ACT_365)
