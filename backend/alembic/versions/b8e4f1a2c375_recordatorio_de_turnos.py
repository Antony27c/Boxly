"""Recordatorio del turno por Telegram: cuándo se mandó

Revision ID: b8e4f1a2c375
Revises: a7d3e9f1b264
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "b8e4f1a2c375"
down_revision: Union[str, Sequence[str], None] = "a7d3e9f1b264"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("turnos", sa.Column("recordatorio_en", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("turnos", "recordatorio_en")
