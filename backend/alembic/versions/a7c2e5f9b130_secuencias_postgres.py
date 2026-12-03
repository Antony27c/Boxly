"""secuencias de Postgres alineadas con los ids existentes

La migración e9a4b2c6d801 inserta el taller principal con ``id = 1`` explícito
y nunca avanza la secuencia: en Postgres ``talleres_id_seq`` queda sin usar y
el primer ``POST /plataforma/talleres`` pide ``nextval = 1``, choca con la PK y
responde un 409 genérico.

Se corrige en general y no solo para talleres: cada tabla con una columna
``id`` respaldada por una secuencia queda con la secuencia en ``MAX(id)`` (o
sin usar si la tabla está vacía), así ningún insert con id explícito, presente
o pasado, deja una secuencia atrás. Es idempotente y no cambia datos. En
SQLite no hace nada: el autoincremento sale del propio ``MAX(rowid)``.

Revision ID: a7c2e5f9b130
Revises: b3e6d9f2a4c7
Create Date: 2026-12-03 13:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "a7c2e5f9b130"
down_revision: Union[str, Sequence[str], None] = "b3e6d9f2a4c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for tabla in sa.inspect(bind).get_table_names():
        columnas = {c["name"] for c in sa.inspect(bind).get_columns(tabla)}
        if "id" not in columnas:
            continue
        secuencia = bind.scalar(
            sa.text("SELECT pg_get_serial_sequence(:tabla, 'id')"), {"tabla": tabla}
        )
        if secuencia is None:
            continue
        # setval(seq, n, false) deja nextval = n: con la tabla vacía, 1.
        bind.execute(
            sa.text(
                f'SELECT setval(:secuencia, COALESCE(MAX(id), 0) + 1, false) FROM "{tabla}"'
            ),
            {"secuencia": secuencia},
        )


def downgrade() -> None:
    # Nada que deshacer: volver a dejar la secuencia atrás solo reintroduciría
    # el choque de PK.
    pass
