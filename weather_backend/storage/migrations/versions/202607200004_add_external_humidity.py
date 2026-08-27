"""Create external weather snapshots.

Revision ID: 202607200004
Revises: 202607200003
Create Date: 2026-07-20 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202607200004"
down_revision: Union[str, None] = "202607200003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "external_weather_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=True),
        sa.Column("humidity", sa.Float(), nullable=True),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_timestamp_epoch", sa.Integer(), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_external_weather_snapshots_captured_at",
        "external_weather_snapshots",
        ["captured_at"],
    )
    op.create_index(
        "ix_external_weather_snapshots_source_timestamp",
        "external_weather_snapshots",
        ["source_timestamp"],
    )
    op.create_index(
        "ix_external_weather_snapshots_source_timestamp_epoch",
        "external_weather_snapshots",
        ["source_timestamp_epoch"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_external_weather_snapshots_source_timestamp_epoch",
        table_name="external_weather_snapshots",
    )
    op.drop_index(
        "ix_external_weather_snapshots_source_timestamp",
        table_name="external_weather_snapshots",
    )
    op.drop_index(
        "ix_external_weather_snapshots_captured_at",
        table_name="external_weather_snapshots",
    )
    op.drop_table("external_weather_snapshots")
