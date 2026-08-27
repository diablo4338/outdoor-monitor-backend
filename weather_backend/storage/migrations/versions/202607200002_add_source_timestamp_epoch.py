"""Add source timestamp epoch.

Revision ID: 202607200002
Revises: 202607200001
Create Date: 2026-07-20 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202607200002"
down_revision: Union[str, None] = "202607200001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "weather_snapshots",
        sa.Column("source_timestamp_epoch", sa.Integer(), nullable=True),
    )
    op.execute(
        """
        UPDATE weather_snapshots
        SET source_timestamp_epoch = CAST(strftime('%s', source_timestamp) AS INTEGER)
        WHERE source_timestamp IS NOT NULL
        """
    )
    op.create_index(
        "ix_weather_snapshots_source_timestamp_epoch",
        "weather_snapshots",
        ["source_timestamp_epoch"],
    )


def downgrade() -> None:
    op.drop_index("ix_weather_snapshots_source_timestamp_epoch", table_name="weather_snapshots")
    op.drop_column("weather_snapshots", "source_timestamp_epoch")
