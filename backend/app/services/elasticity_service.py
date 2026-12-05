"""Service layer for Price Elasticity of Demand analysis."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import DemandElasticityScenarioModel
from app.db.session import DatabaseNotConfiguredError
from app.engine.decimal_math import DB_QUANTUM, decimal_to_str, quantize_db
from app.engine.elasticity import DEFAULT_SHOCK_PCTS, evaluate_demand_elasticity
from app.schemas.elasticity import (
    ElasticityAnalyzeRequest,
    ElasticityAnalyzeResponse,
    ElasticityPointResponse,
)


def run_elasticity_analysis(
    db: Session | None,
    payload: ElasticityAnalyzeRequest,
) -> ElasticityAnalyzeResponse:
    """Run demand elasticity analysis and optionally persist scenario rows."""
    if payload.persist and db is None:
        raise DatabaseNotConfiguredError(
            "DATABASE_URL is not configured; cannot persist demand elasticity scenario."
        )

    shock_tuple = (
        tuple(payload.shock_pcts) if payload.shock_pcts is not None else DEFAULT_SHOCK_PCTS
    )
    custom_tuple = (
        tuple(payload.custom_prices) if payload.custom_prices is not None else None
    )

    output = evaluate_demand_elasticity(
        model_type=payload.model_type,
        baseline_price=payload.baseline_price,
        baseline_quantity=payload.baseline_quantity,
        elasticity_coefficient=payload.elasticity_coefficient,
        shock_pcts=shock_tuple,
        data_classification=payload.data_classification,
        custom_prices=custom_tuple,
    )

    scenario_dicts = [
        {
            "price_shock_pct": decimal_to_str(pt.price_shock_pct, DB_QUANTUM),
            "price": decimal_to_str(pt.price, DB_QUANTUM),
            "estimated_quantity": decimal_to_str(pt.estimated_quantity, DB_QUANTUM),
            "quantity_pct_change": decimal_to_str(pt.quantity_pct_change, DB_QUANTUM),
            "point_elasticity": decimal_to_str(pt.point_elasticity, DB_QUANTUM),
            "notional_uptake": decimal_to_str(pt.notional_uptake, DB_QUANTUM),
        }
        for pt in output.scenarios
    ]

    scenario_id: uuid.UUID | None = None
    persisted = False

    if payload.persist and db is not None:
        row = DemandElasticityScenarioModel(
            bond_id=payload.bond_id,
            pricing_result_id=payload.pricing_result_id,
            model_type=output.model_type.value,
            baseline_price=quantize_db(output.baseline_price, DB_QUANTUM),
            baseline_quantity=quantize_db(output.baseline_quantity, DB_QUANTUM),
            elasticity_coefficient=quantize_db(output.elasticity_coefficient, DB_QUANTUM),
            data_classification=output.data_classification.value,
            assumptions=output.assumptions,
            scenario_points=scenario_dicts,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        scenario_id = row.id
        persisted = True

    return ElasticityAnalyzeResponse(
        scenario_id=scenario_id,
        persisted=persisted,
        model_type=output.model_type,
        baseline_price=output.baseline_price,
        baseline_quantity=output.baseline_quantity,
        elasticity_coefficient=output.elasticity_coefficient,
        data_classification=output.data_classification,
        assumptions=output.assumptions,
        scenarios=[
            ElasticityPointResponse(
                price_shock_pct=pt.price_shock_pct,
                price=pt.price,
                estimated_quantity=pt.estimated_quantity,
                quantity_pct_change=pt.quantity_pct_change,
                point_elasticity=pt.point_elasticity,
                notional_uptake=pt.notional_uptake,
            )
            for pt in output.scenarios
        ],
    )


def list_elasticity_scenarios(
    db: Session, limit: int = 50
) -> list[DemandElasticityScenarioModel]:
    """List saved demand elasticity scenarios newest first."""
    stmt = (
        select(DemandElasticityScenarioModel)
        .order_by(DemandElasticityScenarioModel.created_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())
