"""create resource_artifacts table

Revision ID: 002
Revises: 001
Create Date: 2026-03-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Idempotente para entornos donde la tabla ya pudo haberse creado
    # (por ejemplo, usando ensure_table_* antes de ejecutar Alembic).
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS resource_artifacts (
            id SERIAL PRIMARY KEY,
            dataset_type TEXT NOT NULL,
            year INTEGER,
            raw_path TEXT NOT NULL UNIQUE,
            raw_hash TEXT,
            csv_root TEXT,
            csv_converted INTEGER NOT NULL DEFAULT 0,
            add_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            update_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
        """
    )


def downgrade() -> None:
    op.drop_table("resource_artifacts")

