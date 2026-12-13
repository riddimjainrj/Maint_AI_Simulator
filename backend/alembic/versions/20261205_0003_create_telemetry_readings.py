"""Create the incoming telemetry readings table.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "telemetry_readings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("asset_id", sa.String(length=64), nullable=False),
        sa.Column("asset_name", sa.String(length=200), nullable=False),
        sa.Column("site", sa.String(length=120), nullable=True),
        sa.Column("location", sa.String(length=200), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("units", sa.JSON(), nullable=False),
        sa.Column("threshold_hits", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_telemetry_readings")),
    )
    op.create_index(
        op.f("ix_telemetry_readings_received_at"), "telemetry_readings", ["received_at"]
    )
    op.create_index(
        op.f("ix_telemetry_readings_observed_at"), "telemetry_readings", ["observed_at"]
    )
    op.create_index(
        op.f("ix_telemetry_readings_asset_id"), "telemetry_readings", ["asset_id"]
    )
    op.create_index(
        op.f("ix_telemetry_readings_location"), "telemetry_readings", ["location"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_telemetry_readings_location"), table_name="telemetry_readings")
    op.drop_index(op.f("ix_telemetry_readings_asset_id"), table_name="telemetry_readings")
    op.drop_index(op.f("ix_telemetry_readings_observed_at"), table_name="telemetry_readings")
    op.drop_index(op.f("ix_telemetry_readings_received_at"), table_name="telemetry_readings")
    op.drop_table("telemetry_readings")
