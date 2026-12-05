"""Canonical financial conventions and domain enumerations.

These enums codify the supported market conventions before the quantitative
calculation modules are implemented in the next development phase.
"""

from enum import StrEnum


class DayCountConvention(StrEnum):
    """Supported day-count conventions."""

    ACT_ACT_ICMA = "ACT/ACT_ICMA"
    ACT_ACT_ISDA = "ACT/ACT_ISDA"
    ACT_360 = "ACT/360"
    ACT_365 = "ACT/365"
    US_30_360 = "US_30/360"
    E_30_360 = "30E/360"


class CouponFrequency(StrEnum):
    """Supported bond coupon frequencies."""

    ANNUAL = "ANNUAL"
    SEMI_ANNUAL = "SEMI_ANNUAL"
    QUARTERLY = "QUARTERLY"
    MONTHLY = "MONTHLY"
    ZERO = "ZERO"


class CompoundingConvention(StrEnum):
    """Supported yield compounding assumptions (including zero-coupon configurability)."""

    PERIODIC = "PERIODIC"
    ANNUAL = "ANNUAL"
    SEMI_ANNUAL = "SEMI_ANNUAL"
    QUARTERLY = "QUARTERLY"
    MONTHLY = "MONTHLY"
    CONTINUOUS = "CONTINUOUS"


class ElasticityModelType(StrEnum):
    """Supported parametric demand elasticity models."""

    ISOELASTIC = "ISOELASTIC"
    LINEAR = "LINEAR"


class MarketDataSource(StrEnum):
    """Provenance classification for market data and demand inputs."""

    ACTUAL = "ACTUAL"
    SAMPLE = "SAMPLE"
    SYNTHETIC = "SYNTHETIC"
