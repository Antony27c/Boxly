from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.cliente import Cliente
from app.models.orden import Orden
from app.models.recordatorio_service import RecordatorioService
from app.models.turno import Turno
from app.models.vehiculo import Vehiculo
from app.schemas.paginacion import ParametrosPagina, aplicar, contar


def get_by_id(db: Session, vehiculo_id: int) -> Vehiculo | None:
    return db.get(Vehiculo, vehiculo_id)


def get_by_patente(db: Session, patente: str) -> Vehiculo | None:
    stmt = select(Vehiculo).where(Vehiculo.patente == patente)
    return db.scalar(stmt)


def _stmt_filtrado(
    *,
    cliente_id: int | None,
    mecanico_id: int | None,
    q: str | None,
):
    stmt = select(Vehiculo)
    if cliente_id is not None:
        stmt = stmt.where(Vehiculo.cliente_id == cliente_id)
    if q:
        patron = f"%{q.strip()}%"
        stmt = stmt.where(
            Vehiculo.patente.ilike(patron)
            | Vehiculo.marca.ilike(patron)
            | Vehiculo.modelo.ilike(patron)
            # También por el dueño: el ingreso sugiere autos por apellido.
            | Vehiculo.cliente_id.in_(
                select(Cliente.id).where(
                    Cliente.apellido.ilike(patron) | Cliente.nombre.ilike(patron)
                )
            )
        )
    if mecanico_id is not None:
        stmt = stmt.where(
            Vehiculo.id.in_(select(Orden.vehiculo_id).where(Orden.mecanico_id == mecanico_id))
        )
    return stmt


def list_vehiculos(
    db: Session,
    *,
    cliente_id: int | None = None,
    mecanico_id: int | None = None,
    q: str | None = None,
    pagina: ParametrosPagina | None = None,
) -> list[Vehiculo]:
    stmt = (
        _stmt_filtrado(cliente_id=cliente_id, mecanico_id=mecanico_id, q=q)
        .options(selectinload(Vehiculo.cliente))
        .order_by(Vehiculo.patente, Vehiculo.id)
    )
    if pagina is not None:
        stmt = aplicar(stmt, pagina)
    return list(db.scalars(stmt).all())


def contar_vehiculos(
    db: Session,
    *,
    cliente_id: int | None = None,
    mecanico_id: int | None = None,
    q: str | None = None,
) -> int:
    return contar(
        db, _stmt_filtrado(cliente_id=cliente_id, mecanico_id=mecanico_id, q=q)
    )


def list_ordenes(
    db: Session, vehiculo_id: int, *, mecanico_id: int | None = None
) -> list[Orden]:
    stmt = (
        select(Orden)
        .where(Orden.vehiculo_id == vehiculo_id)
        .order_by(Orden.fecha_ingreso.desc())
    )
    if mecanico_id is not None:
        stmt = stmt.where(Orden.mecanico_id == mecanico_id)
    return list(db.scalars(stmt).all())


def create(db: Session, data: dict) -> Vehiculo:
    vehiculo = Vehiculo(**data)
    db.add(vehiculo)
    db.commit()
    db.refresh(vehiculo)
    return vehiculo


def update(db: Session, vehiculo: Vehiculo, data: dict) -> Vehiculo:
    for key, value in data.items():
        setattr(vehiculo, key, value)
    db.add(vehiculo)
    db.commit()
    db.refresh(vehiculo)
    return vehiculo


def contar_ordenes(db: Session, vehiculo_id: int) -> int:
    return db.scalar(
        select(func.count(Orden.id)).where(Orden.vehiculo_id == vehiculo_id)
    )


def delete(db: Session, vehiculo: Vehiculo) -> None:
    stmt = select(Turno.id).where(Turno.vehiculo_id == vehiculo.id)
    for turno_id in db.scalars(stmt).all():
        db.delete(db.get(Turno, turno_id))
    recordatorios = select(RecordatorioService).where(
        RecordatorioService.vehiculo_id == vehiculo.id
    )
    for recordatorio in db.scalars(recordatorios).all():
        db.delete(recordatorio)
    db.delete(vehiculo)
    db.commit()
