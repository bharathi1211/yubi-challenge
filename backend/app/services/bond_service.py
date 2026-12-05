"""Service layer for Bond CRUD operations."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.db.models import BondModel
from app.engine.conventions import CouponFrequency, DayCountConvention
from app.engine.types import BondSpec
from app.schemas.bond import BondCreate, BondUpdate


def _validate_via_engine(model: BondModel) -> None:
    """Ensure persisted bond terms satisfy pure-engine BondSpec invariants."""
    BondSpec(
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


def create_bond(db: Session, payload: BondCreate) -> BondModel:
    """Create and persist a new bond record."""
    existing = db.scalar(
        select(BondModel).where(BondModel.isin_or_code == payload.isin_or_code)
    )
    if existing is not None:
        raise ConflictError(
            f"A bond with identifier '{payload.isin_or_code}' already exists."
        )

    record = BondModel(
        isin_or_code=payload.isin_or_code,
        issuer=payload.issuer,
        face_value=payload.face_value,
        coupon_rate=payload.coupon_rate,
        issue_date=payload.issue_date,
        dated_date=payload.dated_date,
        first_coupon_date=payload.first_coupon_date,
        maturity_date=payload.maturity_date,
        coupon_frequency=payload.coupon_frequency.value,
        day_count_convention=payload.day_count_convention.value,
        currency=payload.currency,
        default_market_yield=payload.default_market_yield,
        data_origin=payload.data_origin.value,
    )
    _validate_via_engine(record)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_bonds(
    db: Session,
    *,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[BondModel]:
    """List persisted bonds ordered by newest first, with optional search filter."""
    stmt = select(BondModel).order_by(BondModel.created_at.desc())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            BondModel.isin_or_code.ilike(pattern)
            | BondModel.issuer.ilike(pattern)
            | BondModel.day_count_convention.ilike(pattern)
        )
    stmt = stmt.offset(offset).limit(limit)
    return list(db.scalars(stmt).all())


def get_bond(db: Session, bond_id: uuid.UUID) -> BondModel:
    """Fetch a single bond by UUID or raise ResourceNotFoundError."""
    record = db.get(BondModel, bond_id)
    if record is None:
        raise ResourceNotFoundError(f"Bond {bond_id} was not found.")
    return record


def update_bond(db: Session, bond_id: uuid.UUID, payload: BondUpdate) -> BondModel:
    """Update mutable attributes on an existing bond and revalidate."""
    record = get_bond(db, bond_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if value is not None and hasattr(value, "value"):
            setattr(record, field, value.value)
        elif field == "currency" and isinstance(value, str):
            setattr(record, field, value.strip().upper())
        else:
            setattr(record, field, value)

    _validate_via_engine(record)
    db.commit()
    db.refresh(record)
    return record


def delete_bond(db: Session, bond_id: uuid.UUID) -> None:
    """Delete a bond record by UUID."""
    record = get_bond(db, bond_id)
    db.delete(record)
    db.commit()
