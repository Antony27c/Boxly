"""Avisos por Telegram: vínculo del cliente con el bot y canal de cada aviso

Revision ID: a7d3e9f1b264
Revises: e5b1c9d7a304
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "a7d3e9f1b264"
down_revision: Union[str, Sequence[str], None] = "e5b1c9d7a304"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vinculos_telegram",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("taller_id", sa.Integer(), nullable=False),
        sa.Column("cliente_id", sa.Integer(), nullable=False, unique=True),
        sa.Column("chat_id", sa.BigInteger(), nullable=True),
        sa.Column("codigo_hash", sa.String(length=64), nullable=True, unique=True),
        sa.Column("codigo_vence_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("vinculado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["taller_id"], ["talleres.id"], name="fk_vinculos_telegram_taller_id_talleres"
        ),
        sa.ForeignKeyConstraint(
            ["cliente_id"], ["clientes.id"], name="fk_vinculos_telegram_cliente_id_clientes",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_vinculos_telegram_taller_id", "vinculos_telegram", ["taller_id"])
    op.create_index("ix_vinculos_telegram_chat_id", "vinculos_telegram", ["chat_id"])
    op.add_column(
        "notificaciones",
        sa.Column("canal", sa.String(length=20), nullable=False, server_default="email"),
    )


def downgrade() -> None:
    op.drop_column("notificaciones", "canal")
    op.drop_index("ix_vinculos_telegram_chat_id", table_name="vinculos_telegram")
    op.drop_index("ix_vinculos_telegram_taller_id", table_name="vinculos_telegram")
    op.drop_table("vinculos_telegram")
