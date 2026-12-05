"""PostgreSQL / Supabase integration tests (never substitutes SQLite).

Set TEST_DATABASE_URL (or DATABASE_URL) to a PostgreSQL instance to execute.
"""

import os
import uuid
from decimal import Decimal

import pytest
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_session_factory, normalize_database_url, reset_db_cache
from app.main import create_app
from fastapi.testclient import TestClient


def _get_pg_url() -> str | None:
    url = os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not url:
        return None
    norm = normalize_database_url(url)
    if not norm.startswith("postgresql+psycopg://"):
        return None
    return norm


@pytest.mark.skipif(
    _get_pg_url() is None,
    reason="PostgreSQL integration test requires TEST_DATABASE_URL or DATABASE_URL (SQLite is never substituted).",
)
def test_postgres_crud_pricing_persistence_and_elasticity(monkeypatch) -> None:
    pg_url = _get_pg_url()
    assert pg_url is not None
    monkeypatch.setenv("DATABASE_URL", pg_url)
    get_settings.cache_clear()
    reset_db_cache()

    factory = get_session_factory()
    engine = factory.kw["bind"]
    Base.metadata.create_all(bind=engine)

    client = TestClient(create_app())
    unique_code = f"PG-TEST-{uuid.uuid4().hex[:8].upper()}"

    # 1. Create bond
    create_resp = client.post(
        "/api/v1/bonds",
        json={
            "isin_or_code": unique_code,
            "issuer": "PostgreSQL Integration Issuer",
            "face_value": "1000.00",
            "coupon_rate": "0.0750",
            "issue_date": "2025-01-15",
            "maturity_date": "2030-01-15",
            "coupon_frequency": "SEMI_ANNUAL",
            "day_count_convention": "ACT/ACT_ICMA",
            "currency": "INR",
            "default_market_yield": "0.0725",
            "data_origin": "SAMPLE",
        },
    )
    assert create_resp.status_code == 201
    bond_id = create_resp.json()["id"]

    try:
        # 2. Calculate & persist pricing
        price_resp = client.post(
            "/api/v1/pricing/calculate",
            json={
                "bond_id": bond_id,
                "settlement_date": "2026-04-15",
                "input_mode": "YIELD_TO_PRICE",
                "market_yield": "0.0725",
                "compounding_convention": "PERIODIC",
                "persist": True,
            },
        )
        assert price_resp.status_code == 200
        priced = price_resp.json()
        assert priced["persisted"] is True
        result_id = priced["result_id"]

        # 3. Verify cash-flow schedule retrieval
        cf_resp = client.get(f"/api/v1/pricing/results/{result_id}/cash-flows")
        assert cf_resp.status_code == 200
        assert len(cf_resp.json()["items"]) == len(priced["cash_flows"])

        # 4. Verify market data & elasticity persistence
        mkt_resp = client.post(
            "/api/v1/market-data",
            json={
                "valuation_date": "2026-12-04",
                "instrument_or_tenor": "PG Test Curve",
                "currency": "INR",
                "market_yield": "0.0725",
                "data_source": "SYNTHETIC",
            },
        )
        assert mkt_resp.status_code == 201

        el_resp = client.post(
            "/api/v1/elasticity/analyze",
            json={
                "bond_id": bond_id,
                "pricing_result_id": result_id,
                "model_type": "ISOELASTIC",
                "baseline_price": priced["dirty_price"],
                "baseline_quantity": "1000",
                "elasticity_coefficient": "-1.20",
                "data_classification": "SYNTHETIC",
                "persist": True,
            },
        )
        assert el_resp.status_code == 200
        assert Decimal(el_resp.json()["baseline_price"]) == Decimal(priced["dirty_price"])
    finally:
        client.delete(f"/api/v1/bonds/{bond_id}")
