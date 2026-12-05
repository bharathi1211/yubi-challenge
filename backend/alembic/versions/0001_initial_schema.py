"""Initial relational schema for Yubi Bond Pricing Engine.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bonds",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("isin_or_code", sa.String(length=32), nullable=False),
        sa.Column("issuer", sa.String(length=160), nullable=False),
        sa.Column("face_value", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("coupon_rate", sa.Numeric(precision=18, scale=10), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("dated_date", sa.Date(), nullable=True),
        sa.Column("first_coupon_date", sa.Date(), nullable=True),
        sa.Column("maturity_date", sa.Date(), nullable=False),
        sa.Column("coupon_frequency", sa.String(length=16), nullable=False),
        sa.Column("day_count_convention", sa.String(length=24), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("default_market_yield", sa.Numeric(precision=18, scale=10), nullable=True),
        sa.Column("data_origin", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("face_value > 0", name="ck_bonds_face_value_positive"),
        sa.CheckConstraint("coupon_rate >= 0", name="ck_bonds_coupon_rate_non_negative"),
        sa.CheckConstraint("maturity_date > issue_date", name="ck_bonds_maturity_after_issue"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bonds_isin_or_code", "bonds", ["isin_or_code"], unique=True)

    op.create_table(
        "market_data_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("valuation_date", sa.Date(), nullable=False),
        sa.Column("instrument_or_tenor", sa.String(length=80), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("market_yield", sa.Numeric(precision=18, scale=10), nullable=False),
        sa.Column("reference_rate_name", sa.String(length=64), nullable=True),
        sa.Column("reference_rate_value", sa.Numeric(precision=18, scale=10), nullable=True),
        sa.Column("data_source", sa.String(length=16), nullable=False),
        sa.Column("source_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_market_data_snapshots_valuation_date",
        "market_data_snapshots",
        ["valuation_date"],
        unique=False,
    )

    op.create_table(
        "pricing_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("bond_id", sa.Uuid(), nullable=True),
        sa.Column("bond_identifier_snapshot", sa.String(length=32), nullable=False),
        sa.Column("market_data_id", sa.Uuid(), nullable=True),
        sa.Column("settlement_date", sa.Date(), nullable=False),
        sa.Column("input_mode", sa.String(length=24), nullable=False),
        sa.Column("input_yield", sa.Numeric(precision=18, scale=10), nullable=True),
        sa.Column("input_clean_price", sa.Numeric(precision=24, scale=10), nullable=True),
        sa.Column("compounding_convention", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bond_id"], ["bonds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["market_data_id"], ["market_data_snapshots.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pricing_requests_bond_id", "pricing_requests", ["bond_id"], unique=False)

    op.create_table(
        "pricing_results",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("dirty_price", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("clean_price", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("accrued_interest", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("ytm", sa.Numeric(precision=18, scale=10), nullable=False),
        sa.Column("macaulay_duration", sa.Numeric(precision=18, scale=10), nullable=False),
        sa.Column("modified_duration", sa.Numeric(precision=18, scale=10), nullable=False),
        sa.Column("convexity", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("dv01", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column(
            "sensitivity_profile",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("computation_time_us", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["pricing_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id"),
    )

    op.create_table(
        "cash_flow_schedules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("pricing_result_id", sa.Uuid(), nullable=False),
        sa.Column("period_index", sa.Integer(), nullable=False),
        sa.Column("accrual_start_date", sa.Date(), nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("day_count_fraction", sa.Numeric(precision=18, scale=12), nullable=False),
        sa.Column("coupon_amount", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("principal_amount", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("total_cash_flow", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("time_to_payment_years", sa.Numeric(precision=18, scale=12), nullable=False),
        sa.Column("discount_factor", sa.Numeric(precision=24, scale=12), nullable=False),
        sa.Column("present_value", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("is_stub", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["pricing_result_id"], ["pricing_results.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_cash_flow_schedules_pricing_result_id",
        "cash_flow_schedules",
        ["pricing_result_id"],
        unique=False,
    )

    op.create_table(
        "demand_elasticity_scenarios",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("bond_id", sa.Uuid(), nullable=True),
        sa.Column("pricing_result_id", sa.Uuid(), nullable=True),
        sa.Column("model_type", sa.String(length=24), nullable=False),
        sa.Column("baseline_price", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("baseline_quantity", sa.Numeric(precision=24, scale=10), nullable=False),
        sa.Column("elasticity_coefficient", sa.Numeric(precision=18, scale=10), nullable=False),
        sa.Column("data_classification", sa.String(length=16), nullable=False),
        sa.Column("assumptions", sa.Text(), nullable=False),
        sa.Column(
            "scenario_points",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bond_id"], ["bonds.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["pricing_result_id"], ["pricing_results.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("demand_elasticity_scenarios")
    op.drop_index("ix_cash_flow_schedules_pricing_result_id", table_name="cash_flow_schedules")
    op.drop_table("cash_flow_schedules")
    op.drop_table("pricing_results")
    op.drop_index("ix_pricing_requests_bond_id", table_name="pricing_requests")
    op.drop_table("pricing_requests")
    op.drop_index(
        "ix_market_data_snapshots_valuation_date",
        table_name="market_data_snapshots",
    )
    op.drop_table("market_data_snapshots")
    op.drop_index("ix_bonds_isin_or_code", table_name="bonds")
    op.drop_table("bonds")
