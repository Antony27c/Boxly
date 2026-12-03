"""turnos: un auto por horario en cada taller, con o sin mecánico

El índice único parcial ``uq_turnos_mecanico_fecha_hora`` (fecha_hora,
mecanico_id) solo frenaba turnos del mismo mecánico: dos turnos sin mecánico
podían ocupar el mismo horario a la vez y un turno con mecánico ignoraba a
los sin asignar. Lo reemplaza ``uq_turnos_taller_fecha_hora`` (taller_id,
fecha_hora) WHERE estado <> 'cancelado': un solo turno vigente por horario
en cada taller, que es lo que ofrecen la agenda y la landing.

Si la base ya tiene dos turnos vigentes en el mismo horario de un taller, la
migración no elige cuál cancelar: aborta con la lista para resolverlos a mano.

Revision ID: d2b7e4a9c615
Revises: c4f8a2d6e913
Create Date: 2026-12-03 18:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "d2b7e4a9c615"
down_revision: Union[str, Sequence[str], None] = "c4f8a2d6e913"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    repetidos = op.get_bind().execute(
        sa.text(
            "SELECT taller_id, fecha_hora, COUNT(*) FROM turnos "
            "WHERE estado <> 'cancelado' "
            "GROUP BY taller_id, fecha_hora HAVING COUNT(*) > 1 "
            "ORDER BY taller_id, fecha_hora"
        )
    ).all()
    if repetidos:
        detalle = "; ".join(
            f"taller {taller} a las {fecha} ({cantidad} turnos)"
            for taller, fecha, cantidad in repetidos
        )
        raise RuntimeError(
            "Hay turnos vigentes en el mismo horario de un taller: cancelá o "
            f"mové los que sobran y volvé a correr la migración. {detalle}"
        )
    op.drop_index("uq_turnos_mecanico_fecha_hora", table_name="turnos")
    op.create_index(
        "uq_turnos_taller_fecha_hora",
        "turnos",
        ["taller_id", "fecha_hora"],
        unique=True,
        sqlite_where=sa.text("estado <> 'cancelado'"),
        postgresql_where=sa.text("estado <> 'cancelado'"),
    )


def downgrade() -> None:
    op.drop_index("uq_turnos_taller_fecha_hora", table_name="turnos")
    op.create_index(
        "uq_turnos_mecanico_fecha_hora",
        "turnos",
        ["fecha_hora", "mecanico_id"],
        unique=True,
        sqlite_where=sa.text("estado <> 'cancelado' AND mecanico_id IS NOT NULL"),
        postgresql_where=sa.text("estado <> 'cancelado' AND mecanico_id IS NOT NULL"),
    )
