"""Marca propia: logo y color del taller

Revision ID: d1a6b3c4e597
Revises: c9f5a2b3d486
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "d1a6b3c4e597"
down_revision: Union[str, Sequence[str], None] = "c9f5a2b3d486"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("configuracion_taller", sa.Column("marca_color", sa.String(length=7), nullable=True))
    op.add_column("configuracion_taller", sa.Column("marca_logo", sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column("configuracion_taller", "marca_logo")
    op.drop_column("configuracion_taller", "marca_color")
