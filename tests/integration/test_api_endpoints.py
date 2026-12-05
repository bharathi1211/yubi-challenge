"""Integration tests for FastAPI REST endpoints (pricing, elasticity, dashboard, DB guards)."""

from decimal import Decimal

from app.core.config import get_settings
from app.db.session import reset_db_cache
from app.main import create_app
from fastapi.testclient import TestClient


def _client_without_db(monkeypatch) -> TestClient:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    reset_db_cache()
    return TestClient(create_app())


def test_stateless_pricing_yield_to_price_and_price_to_ytm(monkeypatch) -> None:
    client = _client_without_db(monkeypatch)

    bond_payload = {
        "isin_or_code": "API-TEST-2030",
        "issuer": "API Sovereign Test",
        "face_value": "1000.00",
        "coupon_rate": "0.08",
        "issue_date": "2025-01-15",
        "maturity_date": "2030-01-15",
        "coupon_frequency": "SEMI_ANNUAL",
        "day_count_convention": "ACT/ACT_ICMA",
        "currency": "INR",
    }

    resp = client.post(
        "/api/v1/pricing/calculate",
        json={
            "bond": bond_payload,
            "settlement_date": "2026-04-15",
            "input_mode": "YIELD_TO_PRICE",
            "market_yield": "0.0725",
            "compounding_convention": "PERIODIC",
            "persist": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["persisted"] is False
    assert isinstance(data["dirty_price"], str)
    assert isinstance(data["clean_price"], str)
    assert Decimal(data["dirty_price"]) == Decimal(data["clean_price"]) + Decimal(
        data["accrued_interest"]
    )
    assert len(data["cash_flows"]) == 8
    assert len(data["sensitivity_profile"]) == 10

    # Round-trip Price -> YTM
    ytm_resp = client.post(
        "/api/v1/pricing/calculate",
        json={
            "bond": bond_payload,
            "settlement_date": "2026-04-15",
            "input_mode": "PRICE_TO_YTM",
            "target_clean_price": data["clean_price"],
            "compounding_convention": "PERIODIC",
            "persist": False,
        },
    )
    assert ytm_resp.status_code == 200
    ytm_data = ytm_resp.json()
    assert abs(Decimal(ytm_data["ytm"]) - Decimal("0.0725")) < Decimal("1e-9")


def test_pricing_rejects_binary_float_and_invalid_dates(monkeypatch) -> None:
    client = _client_without_db(monkeypatch)

    bad_float_resp = client.post(
        "/api/v1/pricing/calculate",
        json={
            "bond": {
                "isin_or_code": "BAD-FLOAT",
                "issuer": "Test",
                "face_value": 1000.25,
                "coupon_rate": "0.05",
                "issue_date": "2025-01-15",
                "maturity_date": "2030-01-15",
                "coupon_frequency": "ANNUAL",
                "day_count_convention": "ACT/365",
            },
            "settlement_date": "2026-01-15",
            "input_mode": "YIELD_TO_PRICE",
            "market_yield": "0.05",
        },
    )
    assert bad_float_resp.status_code == 422

    bad_settle_resp = client.post(
        "/api/v1/pricing/calculate",
        json={
            "bond": {
                "isin_or_code": "BAD-SETTLE",
                "issuer": "Test",
                "face_value": "1000",
                "coupon_rate": "0.05",
                "issue_date": "2025-01-15",
                "maturity_date": "2030-01-15",
                "coupon_frequency": "ANNUAL",
                "day_count_convention": "ACT/365",
            },
            "settlement_date": "2031-01-15",
            "input_mode": "YIELD_TO_PRICE",
            "market_yield": "0.05",
        },
    )
    assert bad_settle_resp.status_code == 422


def test_elasticity_endpoint_returns_scenarios(monkeypatch) -> None:
    client = _client_without_db(monkeypatch)
    resp = client.post(
        "/api/v1/elasticity/analyze",
        json={
            "model_type": "ISOELASTIC",
            "baseline_price": "1000.00",
            "baseline_quantity": "10000",
            "elasticity_coefficient": "-1.25",
            "data_classification": "SYNTHETIC",
            "persist": False,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["data_classification"] == "SYNTHETIC"
    assert len(body["scenarios"]) == 9


def test_database_endpoints_report_503_honestly_when_unconfigured(monkeypatch) -> None:
    client = _client_without_db(monkeypatch)

    bonds_resp = client.get("/api/v1/bonds")
    assert bonds_resp.status_code == 503
    assert bonds_resp.json()["code"] == "database_not_configured"

    dash_resp = client.get("/api/v1/dashboard/summary")
    assert dash_resp.status_code == 200
    assert dash_resp.json()["database_status"] == "not_configured"
    assert dash_resp.json()["bond_count"] == 0
