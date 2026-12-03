"""fechas: instantes en timestamptz (UTC) y la hora de los turnos sin zona

Regla única (app.db.tipos): todo instante es ``FechaHoraUTC`` (``timestamptz``)
y la hora de un turno es hora de pared del taller (``timestamp`` sin zona).

- ``ordenes``, ``historial_estado``, ``pagos``, ``imagenes_orden``,
  ``notificaciones`` y ``notificaciones_internas`` tenían ``timestamp`` sin
  zona con valores UTC (``now()`` con la sesión en UTC y los
  ``datetime.now(timezone.utc)`` de la app): pasan a ``timestamptz``
  interpretando lo guardado como UTC.
- ``turnos.fecha_hora`` era ``timestamptz`` pero recibía la hora argentina sin
  zona, que Postgres tomaba en la zona de la sesión (UTC en el servidor): pasa
  a ``timestamp`` recuperando esa hora de pared.
- ``notificaciones_internas.repuesto_id``: ``ON DELETE SET NULL`` (borrar un
  repuesto deja sus avisos como historial).

Supone que la sesión de Postgres estuvo en UTC al guardar (es la zona de la
imagen oficial y la que ahora fija app.db.session). En SQLite los valores ya
se guardaban como texto UTC naive y la hora de pared de los turnos: solo
cambia la FK.

Revision ID: c4f8a2d6e913
Revises: a7c2e5f9b130
Create Date: 2026-12-03 18:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "c4f8a2d6e913"
down_revision: Union[str, Sequence[str], None] = "a7c2e5f9b130"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INSTANTES = {
    "ordenes": ("cobro_aprobado_en", "fecha_ingreso", "fecha_estimada_entrega", "fecha_entrega"),
    "historial_estado": ("fecha",),
    "pagos": ("creado_en", "fecha_pago"),
    "imagenes_orden": ("fecha",),
    "notificaciones": ("creado_en",),
    "notificaciones_internas": ("creado_en",),
}
FK_AVISO = "fk_notificaciones_internas_repuesto_repuestos"


def _fk_aviso(ondelete: str | None) -> None:
    with op.batch_alter_table("notificaciones_internas") as batch:
        batch.drop_constraint(FK_AVISO, type_="foreignkey")
        batch.create_foreign_key(FK_AVISO, "repuestos", ["repuesto_id"], ["id"], ondelete=ondelete)


def _tipos(instantes_con_zona: bool) -> None:
    for tabla, columnas in INSTANTES.items():
        for columna in columnas:
            op.alter_column(
                tabla, columna,
                type_=sa.DateTime(timezone=instantes_con_zona),
                postgresql_using=f"{columna} AT TIME ZONE 'UTC'",
            )
    op.alter_column(
        "turnos", "fecha_hora",
        type_=sa.DateTime(timezone=not instantes_con_zona),
        postgresql_using="fecha_hora AT TIME ZONE 'UTC'",
    )


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("SET LOCAL timezone = 'UTC'")
        _tipos(instantes_con_zona=True)
    _fk_aviso("SET NULL")


def downgrade() -> None:
    _fk_aviso(None)
    if op.get_bind().dialect.name == "postgresql":
        op.execute("SET LOCAL timezone = 'UTC'")
        _tipos(instantes_con_zona=False)
