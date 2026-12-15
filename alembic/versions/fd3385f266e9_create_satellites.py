"""create satellites

Revision ID: fd3385f266e9
Revises: 
Create Date: 2026-12-15 23:35:44.166159
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "fd3385f266e9"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "satellites",
        sa.Column("norad_id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("international_designator", sa.String(length=32), nullable=True),
        sa.Column("launch_date", sa.Date(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("satellites")
