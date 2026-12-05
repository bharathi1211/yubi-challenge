"""Parametric Price Elasticity of Demand module (separate from yield sensitivity).

Models how investor quantity demanded Q(P) responds to changes in bond price P.
This microeconomic demand elasticity is explicitly distinct from bond yield
duration/convexity. Because empirical order-book demand curves are unavailable
without proprietary auction data, scenario inputs are labelled SYNTHETIC unless
calibrated from observed bid-book records.
"""

from decimal import Decimal, localcontext

from app.engine.conventions import ElasticityModelType, MarketDataSource
from app.engine.decimal_math import INTERNAL_PRECISION, d_pow
from app.engine.types import ElasticityOutput, ElasticityPoint

DEFAULT_SHOCK_PCTS: tuple[Decimal, ...] = (
    Decimal("-10"),
    Decimal("-5"),
    Decimal("-2"),
    Decimal("-1"),
    Decimal("0"),
    Decimal("1"),
    Decimal("2"),
    Decimal("5"),
    Decimal("10"),
)


def evaluate_demand_elasticity(
    *,
    model_type: ElasticityModelType,
    baseline_price: Decimal,
    baseline_quantity: Decimal,
    elasticity_coefficient: Decimal,
    shock_pcts: tuple[Decimal, ...] = DEFAULT_SHOCK_PCTS,
    data_classification: MarketDataSource = MarketDataSource.SYNTHETIC,
    custom_prices: tuple[Decimal, ...] | None = None,
) -> ElasticityOutput:
    """Evaluate demand quantity Q(P) and notional uptake across price shocks."""
    if baseline_price <= Decimal("0"):
        raise ValueError("baseline_price must be strictly positive.")
    if baseline_quantity <= Decimal("0"):
        raise ValueError("baseline_quantity must be strictly positive.")

    with localcontext() as ctx:
        ctx.prec = INTERNAL_PRECISION
        scenarios: list[ElasticityPoint] = []

        price_pairs: list[tuple[Decimal, Decimal]] = []
        if custom_prices is not None:
            for p in custom_prices:
                if p <= Decimal("0"):
                    raise ValueError("All scenario prices must be strictly positive.")
                pct = ((p - baseline_price) / baseline_price) * Decimal("100")
                price_pairs.append((pct, p))
        else:
            for pct in shock_pcts:
                p = baseline_price * (Decimal("1") + pct / Decimal("100"))
                if p <= Decimal("0"):
                    raise ValueError(f"Shock {pct}% produces non-positive price {p}.")
                price_pairs.append((pct, p))

        for pct, price in price_pairs:
            if model_type == ElasticityModelType.ISOELASTIC:
                ratio = price / baseline_price
                qty = baseline_quantity * d_pow(ratio, elasticity_coefficient)
                point_elast = elasticity_coefficient
            elif model_type == ElasticityModelType.LINEAR:
                slope = elasticity_coefficient * (baseline_quantity / baseline_price)
                raw_qty = baseline_quantity + slope * (price - baseline_price)
                qty = max(Decimal("0"), raw_qty)
                if qty == Decimal("0"):
                    point_elast = Decimal("0")
                else:
                    point_elast = slope * (price / qty)
            else:
                raise ValueError(f"Unsupported elasticity model: {model_type!r}")

            qty_pct_change = ((qty - baseline_quantity) / baseline_quantity) * Decimal("100")
            notional = price * qty

            scenarios.append(
                ElasticityPoint(
                    price_shock_pct=pct,
                    price=price,
                    estimated_quantity=qty,
                    quantity_pct_change=qty_pct_change,
                    point_elasticity=point_elast,
                    notional_uptake=notional,
                )
            )

        assumptions = (
            "Isoelastic constant-elasticity demand Q(P) = Q0 * (P / P0)^e_d; "
            "all parameters are synthetic unless calibrated from observed bid books."
            if model_type == ElasticityModelType.ISOELASTIC
            else "Linear demand Q(P) = max(0, Q0 + e_d * (Q0 / P0) * (P - P0)) with "
            "elasticity e_d defined locally at (P0, Q0); parameters are synthetic."
        )

        return ElasticityOutput(
            model_type=model_type,
            baseline_price=baseline_price,
            baseline_quantity=baseline_quantity,
            elasticity_coefficient=elasticity_coefficient,
            data_classification=data_classification,
            assumptions=assumptions,
            scenarios=tuple(scenarios),
        )
