"""Presupuestos que el cliente responde, y fotos por trabajo

Box Plus y Box Total suman la función `presupuesto_partes`. Solo se agrega el código a la
lista de cada plan: lo que haya editado el superadmin queda igual.

Revision ID: e3b7c5d9a142
Revises: d1a6b3c4e597
Create Date: 2027-01-02
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "e3b7c5d9a142"
down_revision: Union[str, Sequence[str], None] = "d1a6b3c4e597"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_FUNCION = "presupuesto_partes"
_PLANES_CON_FUNCION = ("pro", "profesional")
_planes = sa.table("planes", sa.column("codigo", sa.String), sa.column("funciones", sa.JSON))
_FK_FOTO = "fk_imagenes_orden_detalle_id_detalles_orden"


def _cambiar_funciones(transformar) -> None:
    bind = op.get_bind()
    for codigo, funciones in bind.execute(sa.select(_planes.c.codigo, _planes.c.funciones)).all():
        actuales = list(funciones or [])
        nuevas = transformar(codigo, actuales)
        if nuevas != actuales:
            bind.execute(_planes.update().where(_planes.c.codigo == codigo).values(funciones=nuevas))


def upgrade() -> None:
    op.create_table(
        "presupuestos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("taller_id", sa.Integer(), nullable=False),
        sa.Column("orden_id", sa.Integer(), nullable=False),
        sa.Column("numero", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("por_partes", sa.Boolean(), nullable=False),
        sa.Column("enviado_por_id", sa.Integer(), nullable=False),
        sa.Column("enviado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("recordado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consulta", sa.Text(), nullable=True),
        sa.Column("consultado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("respondido_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("respondido_por_id", sa.Integer(), nullable=True),
        sa.Column("medio", sa.String(length=20), nullable=True),
        sa.Column("visto_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("estado IN ('enviado', 'respondido', 'anulado')", name="ck_presupuestos_estado"),
        sa.ForeignKeyConstraint(["taller_id"], ["talleres.id"], name="fk_presupuestos_taller_id_talleres"),
        sa.ForeignKeyConstraint(["orden_id"], ["ordenes.id"], name="fk_presupuestos_orden_id_ordenes"),
        sa.ForeignKeyConstraint(
            ["enviado_por_id"], ["usuarios.id"], name="fk_presupuestos_enviado_por_id_usuarios"
        ),
        sa.ForeignKeyConstraint(
            ["respondido_por_id"], ["usuarios.id"], name="fk_presupuestos_respondido_por_id_usuarios"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("orden_id", "numero", name="uq_presupuestos_orden_numero"),
    )
    for columna in ("taller_id", "orden_id", "estado"):
        op.create_index(f"ix_presupuestos_{columna}", "presupuestos", [columna])
    op.create_table(
        "presupuesto_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("presupuesto_id", sa.Integer(), nullable=False),
        sa.Column("detalle_id", sa.Integer(), nullable=True),
        sa.Column("descripcion", sa.String(length=200), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(12, 2), nullable=False),
        sa.Column("aceptado", sa.Boolean(), nullable=True),
        sa.Column("fotos", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["presupuesto_id"], ["presupuestos.id"],
            name="fk_presupuesto_items_presupuesto_id_presupuestos",
        ),
        sa.ForeignKeyConstraint(
            ["detalle_id"], ["detalles_orden.id"],
            name="fk_presupuesto_items_detalle_id_detalles_orden", ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for columna in ("presupuesto_id", "detalle_id"):
        op.create_index(f"ix_presupuesto_items_{columna}", "presupuesto_items", [columna])
    with op.batch_alter_table("imagenes_orden") as batch:
        batch.add_column(sa.Column("detalle_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(_FK_FOTO, "detalles_orden", ["detalle_id"], ["id"], ondelete="SET NULL")
        batch.create_index("ix_imagenes_orden_detalle_id", ["detalle_id"])
    _cambiar_funciones(
        lambda codigo, f: [*f, _FUNCION] if codigo in _PLANES_CON_FUNCION and _FUNCION not in f else f
    )


def downgrade() -> None:
    _cambiar_funciones(lambda _, f: [x for x in f if x != _FUNCION])
    with op.batch_alter_table("imagenes_orden") as batch:
        batch.drop_index("ix_imagenes_orden_detalle_id")
        batch.drop_constraint(_FK_FOTO, type_="foreignkey")
        batch.drop_column("detalle_id")
    op.drop_table("presupuesto_items")
    op.drop_table("presupuestos")
