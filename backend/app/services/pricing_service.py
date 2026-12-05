"""Service layer coordinating bond pricing, YTM solving, and persistence."""

import time
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ResourceNotFoundError
from app.db.models import (
    BondModel,
    CashFlowScheduleModel,
    PricingRequestModel,
    PricingResultModel,
)
from app.db.session import DatabaseNotConfiguredError
from app.engine.conventions import CompoundingConvention, CouponFrequency, DayCountConvention
from app.engine.decimal_math import DB_QUANTUM, FRACTION_QUANTUM, decimal_to_str, quantize_db
from app.engine.pricing import build_pricing_output
from app.engine.types import BondSpec
from app.engine.ytm import solve_ytm
from app.schemas.pricing import (
    CashFlowItemResponse,
    PricingCalculateRequest,
    PricingCalculationResponse,
    PricingHistoryItemResponse,
    YieldShiftPointResponse,
)


def _bond_model_to_spec(model: BondModel) -> BondSpec:
    return BondSpec(
        isin_or_code=model.isin_or_code,
        issuer=model.issuer,
        face_value=model.face_value,
        coupon_rate=model.coupon_rate,
        issue_date=model.issue_date,
        dated_date=model.dated_date,
        first_coupon_date=model.first_coupon_date,
        maturity_date=model.maturity_date,
        coupon_frequency=CouponFrequency(model.coupon_frequency),
        day_count_convention=DayCountConvention(model.day_count_convention),
        currency=model.currency,
    )


def calculate_and_optionally_persist(
    db: Session | None,
    payload: PricingCalculateRequest,
) -> PricingCalculationResponse:
    """Execute deterministic Decimal pricing and optionally persist audit rows."""
    bond_model: BondModel | None = None
    if payload.bond_id is not None:
        if db is None:
            raise DatabaseNotConfiguredError(
                "DATABASE_URL is not configured; cannot load saved bond_id from PostgreSQL. "
                "Send an inline `bond` payload for stateless pricing or configure Supabase DATABASE_URL."
            )
        bond_model = db.get(BondModel, payload.bond_id)
        if bond_model is None:
            raise ResourceNotFoundError(f"Bond {payload.bond_id} was not found.")
        bond_spec = _bond_model_to_spec(bond_model)
    else:
        inline = payload.bond
        assert inline is not None
        bond_spec = BondSpec(
            isin_or_code=inline.isin_or_code,
            issuer=inline.issuer,
            face_value=inline.face_value,
            coupon_rate=inline.coupon_rate,
            issue_date=inline.issue_date,
            dated_date=inline.dated_date,
            first_coupon_date=inline.first_coupon_date,
            maturity_date=inline.maturity_date,
            coupon_frequency=inline.coupon_frequency,
            day_count_convention=inline.day_count_convention,
            currency=inline.currency,
        )

    if payload.persist and db is None:
        raise DatabaseNotConfiguredError(
            "DATABASE_URL is not configured; cannot persist pricing result."
        )

    start_ns = time.perf_counter_ns()

    if payload.input_mode == "YIELD_TO_PRICE":
        assert payload.market_yield is not None
        resolved_yield = payload.market_yield
    else:
        assert payload.target_clean_price is not None
        resolved_yield = solve_ytm(
            bond_spec,
            payload.settlement_date,
            payload.target_clean_price,
            is_clean_price=True,
            compounding=payload.compounding_convention,
        )

    output = build_pricing_output(
        bond=bond_spec,
        settlement_date=payload.settlement_date,
        market_yield=resolved_yield,
        compounding=payload.compounding_convention,
    )

    elapsed_us = max(1, (time.perf_counter_ns() - start_ns) // 1000)

    # Enforce exact clean + accrued == dirty invariant at DB/API quantization
    dirty_q = quantize_db(output.dirty_price, DB_QUANTUM)
    accrued_q = quantize_db(output.accrued_interest, DB_QUANTUM)
    clean_q = dirty_q - accrued_q
    ytm_q = quantize_db(output.ytm, DB_QUANTUM)
    mac_q = quantize_db(output.macaulay_duration, DB_QUANTUM)
    mod_q = quantize_db(output.modified_duration, DB_QUANTUM)
    conv_q = quantize_db(output.convexity, DB_QUANTUM)
    dv01_q = quantize_db(output.dv01, DB_QUANTUM)

    sensitivity_dicts = [
        {
            "shift_bps": pt.shift_bps,
            "shifted_yield": decimal_to_str(pt.shifted_yield, DB_QUANTUM),
            "dirty_price": decimal_to_str(pt.dirty_price, DB_QUANTUM),
            "clean_price": decimal_to_str(pt.clean_price, DB_QUANTUM),
            "dirty_price_change": decimal_to_str(pt.dirty_price_change, DB_QUANTUM),
            "taylor_approx_change": decimal_to_str(pt.taylor_approx_change, DB_QUANTUM),
        }
        for pt in output.sensitivity_profile
    ]

    request_id: uuid.UUID | None = None
    result_id: uuid.UUID | None = None
    persisted = False

    if payload.persist and db is not None:
        req_row = PricingRequestModel(
            bond_id=bond_model.id if bond_model else None,
            bond_identifier_snapshot=bond_spec.isin_or_code,
            market_data_id=payload.market_data_id,
            settlement_date=payload.settlement_date,
            input_mode=payload.input_mode,
            input_yield=payload.market_yield,
            input_clean_price=payload.target_clean_price,
            compounding_convention=payload.compounding_convention.value,
        )
        db.add(req_row)
        db.flush()

        res_row = PricingResultModel(
            request_id=req_row.id,
            dirty_price=dirty_q,
            clean_price=clean_q,
            accrued_interest=accrued_q,
            ytm=ytm_q,
            macaulay_duration=mac_q,
            modified_duration=mod_q,
            convexity=conv_q,
            dv01=dv01_q,
            sensitivity_profile=sensitivity_dicts,
            computation_time_us=elapsed_us,
        )
        db.add(res_row)
        db.flush()

        for cf in output.cash_flows:
            db.add(
                CashFlowScheduleModel(
                    pricing_result_id=res_row.id,
                    period_index=cf.period_index,
                    accrual_start_date=cf.accrual_start_date,
                    payment_date=cf.payment_date,
                    day_count_fraction=quantize_db(cf.day_count_fraction, FRACTION_QUANTUM),
                    coupon_amount=quantize_db(cf.coupon_amount, DB_QUANTUM),
                    principal_amount=quantize_db(cf.principal_amount, DB_QUANTUM),
                    total_cash_flow=quantize_db(cf.total_cash_flow, DB_QUANTUM),
                    time_to_payment_years=quantize_db(
                        cf.time_to_payment_years, FRACTION_QUANTUM
                    ),
                    discount_factor=quantize_db(cf.discount_factor, FRACTION_QUANTUM),
                    present_value=quantize_db(cf.present_value, DB_QUANTUM),
                    is_stub=cf.is_stub,
                )
            )

        db.commit()
        request_id = req_row.id
        result_id = res_row.id
        persisted = True

    return PricingCalculationResponse(
        request_id=request_id,
        result_id=result_id,
        persisted=persisted,
        bond_id=bond_model.id if bond_model else None,
        bond_identifier=bond_spec.isin_or_code,
        currency=bond_spec.currency,
        settlement_date=payload.settlement_date,
        input_mode=payload.input_mode,
        compounding_convention=CompoundingConvention(output.compounding_convention),
        compounding_frequency=output.compounding_frequency,
        dirty_price=dirty_q,
        clean_price=clean_q,
        accrued_interest=accrued_q,
        ytm=ytm_q,
        macaulay_duration=mac_q,
        modified_duration=mod_q,
        convexity=conv_q,
        dv01=dv01_q,
        cash_flows=[
            CashFlowItemResponse(
                period_index=cf.period_index,
                accrual_start_date=cf.accrual_start_date,
                payment_date=cf.payment_date,
                day_count_fraction=cf.day_count_fraction,
                coupon_amount=cf.coupon_amount,
                principal_amount=cf.principal_amount,
                total_cash_flow=cf.total_cash_flow,
                time_to_payment_years=cf.time_to_payment_years,
                discount_factor=cf.discount_factor,
                present_value=cf.present_value,
                is_stub=cf.is_stub,
            )
            for cf in output.cash_flows
        ],
        sensitivity_profile=[
            YieldShiftPointResponse(
                shift_bps=pt.shift_bps,
                shifted_yield=pt.shifted_yield,
                dirty_price=pt.dirty_price,
                clean_price=pt.clean_price,
                dirty_price_change=pt.dirty_price_change,
                taylor_approx_change=pt.taylor_approx_change,
            )
            for pt in output.sensitivity_profile
        ],
        computation_time_us=elapsed_us,
        schedule_convention_note=output.schedule_convention_note,
    )


def list_pricing_history(db: Session, limit: int = 50) -> list[PricingHistoryItemResponse]:
    """Retrieve recent persisted pricing calculations."""
    stmt = (
        select(PricingRequestModel)
        .options(joinedload(PricingRequestModel.result))
        .order_by(PricingRequestModel.created_at.desc())
        .limit(limit)
    )
    requests = db.scalars(stmt).all()
    items: list[PricingHistoryItemResponse] = []
    for req in requests:
        if req.result is None:
            continue
        res = req.result
        items.append(
            PricingHistoryItemResponse(
                request_id=req.id,
                result_id=res.id,
                bond_id=req.bond_id,
                bond_identifier=req.bond_identifier_snapshot,
                settlement_date=req.settlement_date,
                input_mode=req.input_mode,
                compounding_convention=req.compounding_convention,
                dirty_price=res.dirty_price,
                clean_price=res.clean_price,
                accrued_interest=res.accrued_interest,
                ytm=res.ytm,
                macaulay_duration=res.macaulay_duration,
                modified_duration=res.modified_duration,
                convexity=res.convexity,
                dv01=res.dv01,
                computation_time_us=res.computation_time_us,
                created_at=res.created_at,
            )
        )
    return items


def get_cash_flows_for_result(
    db: Session, result_id: uuid.UUID
) -> list[CashFlowScheduleModel]:
    """Fetch persisted cash-flow schedule rows for a pricing result."""
    res = db.get(PricingResultModel, result_id)
    if res is None:
        raise ResourceNotFoundError(f"Pricing result {result_id} was not found.")
    stmt = (
        select(CashFlowScheduleModel)
        .where(CashFlowScheduleModel.pricing_result_id == result_id)
        .order_by(CashFlowScheduleModel.period_index.asc())
    )
    return list(db.scalars(stmt).all())
