"""Shared Pydantic v2 Decimal types and serialization helpers."""

from decimal import Decimal
from typing import Annotated, Any

from pydantic import BeforeValidator, PlainSerializer

from app.engine.decimal_math import DB_QUANTUM, FRACTION_QUANTUM, decimal_to_str, to_decimal


def _validate_strict_decimal(value: Any) -> Decimal:
    """Parse Decimal from str, int, or Decimal; reject binary floats."""
    if isinstance(value, float):
        raise ValueError(
            "Pass financial values as exact decimal strings (e.g. '0.075') rather than binary floats."
        )
    return to_decimal(value, "decimal_field")


StrictDecimal = Annotated[
    Decimal,
    BeforeValidator(_validate_strict_decimal),
    PlainSerializer(lambda v: decimal_to_str(v, DB_QUANTUM), return_type=str),
]

StrictFractionDecimal = Annotated[
    Decimal,
    BeforeValidator(_validate_strict_decimal),
    PlainSerializer(lambda v: decimal_to_str(v, FRACTION_QUANTUM), return_type=str),
]
