"""Pure Decimal arithmetic helpers with explicit internal, DB, and display precision.

Binary floating-point values are intentionally rejected at engine boundaries so
all monetary, rate, discount-factor, and solver calculations remain deterministic.
"""

from decimal import ROUND_HALF_UP, Decimal, localcontext

INTERNAL_PRECISION = 34
DB_QUANTUM = Decimal("0.0000000001")       # 10 decimal places (NUMERIC(24, 10))
FRACTION_QUANTUM = Decimal("0.000000000001")  # 12 decimal places (NUMERIC(18, 12))
DISPLAY_PRICE_QUANTUM = Decimal("0.01")
DISPLAY_RATE_QUANTUM = Decimal("0.000001")

DecimalInput = Decimal | int | str


def to_decimal(value: DecimalInput, field_name: str = "value") -> Decimal:
    """Convert Decimal, int, or str into Decimal; strictly reject float."""
    if isinstance(value, bool):
        raise TypeError(f"{field_name} cannot be a boolean.")
    if isinstance(value, float):
        raise TypeError(
            f"{field_name} received a binary float ({value!r}); pass Decimal, int, or str."
        )
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"{field_name} must be finite, got {value!r}.")
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"{field_name} cannot be empty.")
        try:
            parsed = Decimal(stripped)
        except Exception as exc:
            raise ValueError(f"{field_name} is not a valid decimal string: {value!r}") from exc
        if not parsed.is_finite():
            raise ValueError(f"{field_name} must be finite, got {value!r}.")
        return parsed
    raise TypeError(f"{field_name} must be Decimal, int, or str, got {type(value).__name__}.")


def d_exp(x: Decimal) -> Decimal:
    """Compute e**x using 34-digit Decimal precision."""
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        return x.exp()


def d_ln(x: Decimal) -> Decimal:
    """Compute natural logarithm ln(x) for x > 0 using 34-digit Decimal precision."""
    if x <= Decimal("0"):
        raise ValueError(f"Natural logarithm requires a positive input, got {x}.")
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        return x.ln()


def d_pow(base: Decimal, exponent: Decimal) -> Decimal:
    """Compute base**exponent purely in Decimal via exp(exponent * ln(base))."""
    if exponent == Decimal("0"):
        return Decimal("1")
    if base == Decimal("1"):
        return Decimal("1")
    if base <= Decimal("0"):
        raise ValueError(f"Fractional power requires positive base, got {base}.")
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        return (exponent * base.ln()).exp()


def quantize_db(value: Decimal, quantum: Decimal = DB_QUANTUM) -> Decimal:
    """Round a Decimal to storage/API precision using ROUND_HALF_UP."""
    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        return value.quantize(quantum, rounding=ROUND_HALF_UP)


def decimal_to_str(value: Decimal, quantum: Decimal = DB_QUANTUM) -> str:
    """Serialize a Decimal to a fixed-point string (no scientific notation)."""
    quantized = quantize_db(value, quantum)
    return format(quantized, "f")
