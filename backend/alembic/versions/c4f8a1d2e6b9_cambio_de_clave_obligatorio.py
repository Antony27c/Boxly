"""cambio de clave obligatorio en usuarios

Marca a quien entra con una contraseña temporal (alta de taller o
restablecimiento): hasta que elija la suya, la API solo le deja ver su perfil,
cambiar la clave y salir. Las cuentas existentes quedan sin la marca.

Revision ID: c4f8a1d2e6b9
Revises: a7c2e5f9b130
Create Date: 2026-12-03 18:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "c4f8a1d2e6b9"
down_revision: Union[str, Sequence[str], None] = "a7c2e5f9b130"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "usuarios",
        sa.Column(
            "debe_cambiar_password",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as batch:
        batch.drop_column("debe_cambiar_password")
