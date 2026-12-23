"""Planes: nombres comerciales Box, Box Plus y Box Total

Revision ID: e5b1c9d7a304
Revises: c4f8a1d2e6b9
Create Date: 2026-12-05

Solo cambia el nombre visible; los códigos (esencial, pro, profesional) quedan
igual. Un plan que el superadmin ya renombró a mano no se toca.
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "e5b1c9d7a304"
down_revision: Union[str, Sequence[str], None] = "c4f8a1d2e6b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (código, nombre anterior, nombre nuevo)
NOMBRES = [
    ("esencial", "Esencial", "Box"),
    ("pro", "Pro", "Box Plus"),
    ("profesional", "Profesional", "Box Total"),
]

_renombrar = sa.text("UPDATE planes SET nombre = :nuevo WHERE codigo = :codigo AND nombre = :viejo")


def upgrade() -> None:
    for codigo, viejo, nuevo in NOMBRES:
        op.execute(_renombrar.bindparams(codigo=codigo, viejo=viejo, nuevo=nuevo))


def downgrade() -> None:
    for codigo, viejo, nuevo in NOMBRES:
        op.execute(_renombrar.bindparams(codigo=codigo, viejo=nuevo, nuevo=viejo))
