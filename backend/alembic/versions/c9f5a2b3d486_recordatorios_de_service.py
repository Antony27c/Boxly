"""Recordatorios de service por vehículo

Revision ID: c9f5a2b3d486
Revises: b8e4f1a2c375
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "c9f5a2b3d486"
down_revision: Union[str, Sequence[str], None] = "b8e4f1a2c375"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "recordatorios_service",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("taller_id", sa.Integer(), nullable=False),
        sa.Column("vehiculo_id", sa.Integer(), nullable=False),
        sa.Column("trabajo", sa.String(length=120), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("km", sa.Integer(), nullable=True),
        sa.Column("avisado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("canal", sa.String(length=20), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["taller_id"], ["talleres.id"], name="fk_recordatorios_service_taller_id_talleres"
        ),
        sa.ForeignKeyConstraint(
            ["vehiculo_id"], ["vehiculos.id"],
            name="fk_recordatorios_service_vehiculo_id_vehiculos", ondelete="CASCADE",
        ),
    )
    for columna in ("taller_id", "vehiculo_id", "fecha"):
        op.create_index(f"ix_recordatorios_service_{columna}", "recordatorios_service", [columna])


def downgrade() -> None:
    op.drop_table("recordatorios_service")
