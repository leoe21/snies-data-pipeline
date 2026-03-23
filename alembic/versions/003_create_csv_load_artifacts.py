"""create csv_load_artifacts table

Revision ID: 003
Revises: 002
Create Date: 2026-03-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "csv_load_artifacts",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("dataset_type", sa.Text(), nullable=False),
        sa.Column("csv_path", sa.Text(), nullable=False),
        sa.Column("csv_hash", sa.Text(), nullable=True),
        sa.Column("target_table", sa.Text(), nullable=False),
        sa.Column("csv_loaded", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("add_date", sa.TIMESTAMP(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.Column("update_date", sa.TIMESTAMP(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("csv_path", name="uq_csv_load_artifacts_csv_path"),
    )


def downgrade() -> None:
    op.drop_table("csv_load_artifacts")

