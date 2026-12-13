"""Create one report record per active telemetry anomaly episode.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "maintenance_reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("asset_id", sa.String(length=64), nullable=False),
        sa.Column("asset_name", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("observations", sa.JSON(), nullable=False),
        sa.Column("recommended_checks", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_maintenance_reports")),
    )
    op.create_index(op.f("ix_maintenance_reports_created_at"), "maintenance_reports", ["created_at"])
    op.create_index(op.f("ix_maintenance_reports_asset_id"), "maintenance_reports", ["asset_id"])
    op.create_index(op.f("ix_maintenance_reports_status"), "maintenance_reports", ["status"])


def downgrade() -> None:
    op.drop_index(op.f("ix_maintenance_reports_status"), table_name="maintenance_reports")
    op.drop_index(op.f("ix_maintenance_reports_asset_id"), table_name="maintenance_reports")
    op.drop_index(op.f("ix_maintenance_reports_created_at"), table_name="maintenance_reports")
    op.drop_table("maintenance_reports")
