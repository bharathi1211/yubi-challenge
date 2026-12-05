"""Safeguarded Newton-Raphson + bisection Yield-to-Maturity solver in pure Decimal."""

from datetime import date
from decimal import Decimal, localcontext

from app.engine.conventions import CompoundingConvention
from app.engine.decimal_math import INTERNAL_PRECISION, d_exp, d_ln
from app.engine.pricing import (
    compute_accrued_and_schedule,
    resolve_compounding_frequency,
)
from app.engine.types import BondSpec

YTM_TOLERANCE = Decimal("1e-12")
MAX_ITERATIONS = 120


def _price_and_derivative(
    schedule_rows: list[tuple],
    y: Decimal,
    comp_freq: int | None,
) -> tuple[Decimal, Decimal]:
    """Return (P_dirty(y), dP_dirty/dy) in Decimal using cached ln(1+y/m)."""
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        if comp_freq is None:
            rate_factor = -y
            denom = None
        else:
            m = Decimal(comp_freq)
            denom = Decimal("1") + y / m
            if denom <= Decimal("0"):
                raise ValueError(f"1 + y/m must remain positive, got {denom}.")
            rate_factor = Decimal("0") if denom == Decimal("1") else -m * d_ln(denom)

        price = Decimal("0")
        deriv = Decimal("0")
        for _, _, coupon_amt, principal_amt, t_years in schedule_rows:
            cf = coupon_amt + principal_amt
            df = (
                Decimal("1")
                if t_years == Decimal("0") or rate_factor == Decimal("0")
                else d_exp(rate_factor * t_years)
            )
            pv = cf * df
            price += pv
            if denom is None:
                deriv -= t_years * pv
            else:
                deriv -= (t_years / denom) * pv
        return price, deriv


def solve_ytm(
    bond: BondSpec,
    settlement_date: date,
    target_price: Decimal,
    *,
    is_clean_price: bool = True,
    compounding: CompoundingConvention = CompoundingConvention.PERIODIC,
    tolerance: Decimal = YTM_TOLERANCE,
) -> Decimal:
    """Solve for Yield to Maturity given target clean or dirty price.

    Uses safeguarded Newton-Raphson inside a dynamically bracketed interval
    with automatic bisection fallback for guaranteed monotonic convergence.
    """
    if target_price <= Decimal("0"):
        raise ValueError("Target bond price must be strictly positive to solve YTM.")

    comp_freq = resolve_compounding_frequency(bond, compounding)
    accrued_interest, schedule_rows = compute_accrued_and_schedule(bond, settlement_date)

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        target_dirty = target_price + accrued_interest if is_clean_price else target_price
        if target_dirty <= Decimal("0"):
            raise ValueError("Target dirty price must be strictly positive.")

        # Domain lower bound: y > -comp_freq (or -0.99 for continuous)
        min_domain = (
            Decimal("-0.99")
            if comp_freq is None
            else -Decimal(comp_freq) + Decimal("0.0001")
        )

        low = max(min_domain, Decimal("-0.50"))
        high = Decimal("0.50")

        def f(y_val: Decimal) -> Decimal:
            p, _ = _price_and_derivative(schedule_rows, y_val, comp_freq)
            return p - target_dirty

        f_low = f(low)
        while f_low < Decimal("0") and low > min_domain:
            next_low = low * Decimal("2") if low < Decimal("0") else Decimal("-0.50")
            low = max(min_domain, next_low)
            f_low = f(low)
            if low == min_domain and f_low < Decimal("0"):
                raise ValueError(
                    "Target price exceeds maximum feasible price within valid yield domain."
                )

        f_high = f(high)
        expand_steps = 0
        while f_high > Decimal("0") and expand_steps < 30:
            high *= Decimal("2")
            f_high = f(high)
            expand_steps += 1

        if f_low < Decimal("0") or f_high > Decimal("0"):
            raise ValueError(
                f"Unable to bracket YTM for target dirty price {target_dirty}."
            )

        # Initial guess: coupon rate if positive, else midpoint
        guess = bond.coupon_rate if low < bond.coupon_rate < high else (low + high) / Decimal("2")

        for _ in range(MAX_ITERATIONS):
            p_val, dp_dy = _price_and_derivative(schedule_rows, guess, comp_freq)
            diff = p_val - target_dirty
            if abs(diff) <= tolerance:
                return guess

            # Update bracket using monotonic property (f is strictly decreasing)
            if diff > Decimal("0"):
                low = guess
            else:
                high = guess

            if abs(high - low) <= tolerance:
                return (low + high) / Decimal("2")

            newton_candidate: Decimal | None = None
            if dp_dy != Decimal("0"):
                cand = guess - diff / dp_dy
                if low < cand < high:
                    newton_candidate = cand

            guess = (
                newton_candidate
                if newton_candidate is not None
                else (low + high) / Decimal("2")
            )

        return (low + high) / Decimal("2")
