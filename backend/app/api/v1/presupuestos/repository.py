"""Consultas de presupuestos. Sin dependencias del servicio de órdenes, que también las usa."""
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, selectinload

from app.models.imagen_orden import ImagenOrden
from app.models.orden import Orden
from app.models.presupuesto import Presupuesto, PresupuestoItem


def listar(db: Session, orden_id: int) -> list[Presupuesto]:
    return list(
        db.scalars(
            select(Presupuesto)
            .where(Presupuesto.orden_id == orden_id)
            .options(selectinload(Presupuesto.items), selectinload(Presupuesto.respondido_por))
            .order_by(Presupuesto.numero.desc())
            .execution_options(populate_existing=True)
        )
    )


def abierto(db: Session, orden_id: int) -> Presupuesto | None:
    """El que espera respuesta: como mucho hay uno por orden."""
    return db.scalar(
        select(Presupuesto).where(Presupuesto.orden_id == orden_id, Presupuesto.estado == "enviado")
    )


def lineas_esperando(db: Session, orden_id: int) -> set[int]:
    return _lineas(db, orden_id, Presupuesto.estado == "enviado")


def lineas_aceptadas(db: Session, orden_id: int) -> set[int]:
    return _lineas(db, orden_id, PresupuestoItem.aceptado.is_(True))


def _lineas(db: Session, orden_id: int, condicion) -> set[int]:
    return set(
        db.scalars(
            select(PresupuestoItem.detalle_id)
            .join(Presupuesto)
            .where(
                Presupuesto.orden_id == orden_id, PresupuestoItem.detalle_id.is_not(None), condicion
            )
        )
    )


def soltar_linea(db: Session, detalle_id: int) -> None:
    """Antes de borrar una línea: el presupuesto y las fotos quedan como historial."""
    for columna in (PresupuestoItem.detalle_id, ImagenOrden.detalle_id):
        db.execute(update(columna.class_).where(columna == detalle_id).values(detalle_id=None))


def borrar_de_orden(db: Session, orden_id: int) -> None:
    ids = select(Presupuesto.id).where(Presupuesto.orden_id == orden_id)
    db.execute(
        delete(PresupuestoItem)
        .where(PresupuestoItem.presupuesto_id.in_(ids))
        .execution_options(synchronize_session=False)
    )
    db.execute(
        delete(Presupuesto)
        .where(Presupuesto.orden_id == orden_id)
        .execution_options(synchronize_session=False)
    )


def sin_cerrar(db: Session, limite: int) -> list[Presupuesto]:
    """Los que esperan respuesta y los respondidos que el mostrador no miró."""
    return list(
        db.scalars(
            select(Presupuesto)
            .join(Presupuesto.orden)
            .where(
                (Presupuesto.estado == "enviado")
                | ((Presupuesto.estado == "respondido") & Presupuesto.visto_en.is_(None))
            )
            .options(
                selectinload(Presupuesto.items),
                selectinload(Presupuesto.orden).selectinload(Orden.cliente),
                selectinload(Presupuesto.orden).selectinload(Orden.vehiculo),
            )
            .order_by(Presupuesto.id)
            .limit(limite)
        )
    )
