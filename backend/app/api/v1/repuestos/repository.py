from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.detalle_orden import DetalleOrden
from app.models.notificacion import NotificacionInterna
from app.models.repuesto import Repuesto
from app.schemas.paginacion import ParametrosPagina, aplicar, contar


def get_by_id(db: Session, repuesto_id: int) -> Repuesto | None:
    return db.get(Repuesto, repuesto_id)


def get_bloqueado(db: Session, repuesto_id: int) -> Repuesto | None:
    """El repuesto con lock de fila (FOR UPDATE; SQLite lo ignora) y datos frescos.

    Serializa el ajuste y el borrado con los movimientos de las órdenes, que
    también escriben la fila. El flush previo evita que ``populate_existing``
    pise cambios pendientes de la sesión (``autoflush`` está apagado).
    """
    db.flush()
    return db.scalar(
        select(Repuesto)
        .where(Repuesto.id == repuesto_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def get_by_codigo(db: Session, codigo: str) -> Repuesto | None:
    return db.scalar(select(Repuesto).where(Repuesto.codigo == codigo))


def _stmt_filtrado(*, solo_activos: bool, q: str | None):
    stmt = select(Repuesto)
    if solo_activos:
        stmt = stmt.where(Repuesto.activo.is_(True))
    if q:
        patron = f"%{q.strip()}%"
        stmt = stmt.where(Repuesto.codigo.ilike(patron) | Repuesto.nombre.ilike(patron))
    return stmt


def list_repuestos(
    db: Session,
    *,
    solo_activos: bool = False,
    q: str | None = None,
    pagina: ParametrosPagina | None = None,
) -> list[Repuesto]:
    stmt = _stmt_filtrado(solo_activos=solo_activos, q=q).order_by(
        Repuesto.nombre, Repuesto.id
    )
    if pagina is not None:
        stmt = aplicar(stmt, pagina)
    return list(db.scalars(stmt).all())


def contar_repuestos(
    db: Session, *, solo_activos: bool = False, q: str | None = None
) -> int:
    return contar(db, _stmt_filtrado(solo_activos=solo_activos, q=q))


def list_stock_bajo(db: Session) -> list[Repuesto]:
    stmt = (
        select(Repuesto)
        .where(Repuesto.activo.is_(True), Repuesto.stock <= Repuesto.stock_minimo)
        .order_by(Repuesto.stock, Repuesto.nombre)
    )
    return list(db.scalars(stmt).all())


def create(db: Session, data: dict) -> Repuesto:
    repuesto = Repuesto(**data)
    db.add(repuesto)
    db.commit()
    db.refresh(repuesto)
    return repuesto


def tiene_detalles(db: Session, repuesto_id: int) -> bool:
    return (
        db.scalar(
            select(DetalleOrden.id).where(DetalleOrden.repuesto_id == repuesto_id).limit(1)
        )
        is not None
    )


def desvincular_avisos(db: Session, repuesto_id: int) -> None:
    """Los avisos de stock del repuesto quedan sin repuesto (el mensaje ya trae
    nombre y código): son historial del taller y la FK no tiene ``ondelete``."""
    db.execute(
        update(NotificacionInterna)
        .where(NotificacionInterna.repuesto_id == repuesto_id)
        .values(repuesto_id=None)
    )


def delete(db: Session, repuesto: Repuesto) -> None:
    db.delete(repuesto)
    db.commit()
