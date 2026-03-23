"""create get_resource_id table

Revision ID: 001
Revises:
Create Date: 2025-03-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Idempotente para entornos de laboratorio donde la tabla puede ya existir.
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS get_resource_id (
            id SERIAL PRIMARY KEY,
            href TEXT NOT NULL UNIQUE,
            title TEXT,
            download INTEGER NOT NULL DEFAULT 0,
            add_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            update_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
        """
    )


def downgrade() -> None:
    op.drop_table("get_resource_id")
