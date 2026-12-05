"""Bond registry CRUD endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.bond import BondCreate, BondListResponse, BondResponse, BondUpdate
from app.services import bond_service

router = APIRouter(prefix="/bonds", tags=["Bonds"])


@router.post("", response_model=BondResponse, status_code=status.HTTP_201_CREATED)
def create_bond(payload: BondCreate, db: Session = Depends(get_db)) -> BondResponse:
    """Register a new bond term sheet in PostgreSQL."""
    record = bond_service.create_bond(db, payload)
    return BondResponse.model_validate(record)


@router.get("", response_model=BondListResponse)
def list_bonds(
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> BondListResponse:
    """List persisted bond records with optional text search."""
    items = bond_service.list_bonds(db, search=search, limit=limit, offset=offset)
    return BondListResponse(
        items=[BondResponse.model_validate(item) for item in items],
        total=len(items),
    )


@router.get("/{bond_id}", response_model=BondResponse)
def get_bond(bond_id: uuid.UUID, db: Session = Depends(get_db)) -> BondResponse:
    """Retrieve a single bond by UUID."""
    record = bond_service.get_bond(db, bond_id)
    return BondResponse.model_validate(record)


@router.put("/{bond_id}", response_model=BondResponse)
def update_bond(
    bond_id: uuid.UUID,
    payload: BondUpdate,
    db: Session = Depends(get_db),
) -> BondResponse:
    """Update an existing bond term sheet."""
    record = bond_service.update_bond(db, bond_id, payload)
    return BondResponse.model_validate(record)


@router.delete("/{bond_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bond(bond_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    """Delete a bond record."""
    bond_service.delete_bond(db, bond_id)
