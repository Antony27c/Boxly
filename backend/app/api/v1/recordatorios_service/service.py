"""Próximos services de cada vehículo (función ``recordatorios_service`` del plan)."""
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.telegram.service import chat_del_cliente
from app.api.v1.vehiculos.service import obtener_o_404
from app.core.funciones import FUNCION_RECORDATORIOS_SERVICE, taller_tiene
from app.models import RecordatorioService, Taller, Vehiculo
from app.schemas.recordatorio_service import (
    RecordatorioServiceCreate,
    RecordatorioServiceResponse,
    RecordatoriosVehiculoResponse,
)

MAXIMO_PENDIENTES = 10


def _disponible(db: Session, taller_id: int) -> bool:
    return taller_tiene(db, db.get(Taller, taller_id), FUNCION_RECORDATORIOS_SERVICE)


def _del_vehiculo(vehiculo_id: int):
    return select(RecordatorioService).where(RecordatorioService.vehiculo_id == vehiculo_id)


def canal_de_contacto(db: Session, vehiculo: Vehiculo) -> str | None:
    """Telegram si el dueño lo activó; si no, su correo. Uno solo, para no repetir."""
    if chat_del_cliente(db, vehiculo.cliente_id, vehiculo.taller_id) is not None:
        return "telegram"
    return "email" if vehiculo.cliente.email else None


def listar(
    db: Session, vehiculo_id: int, mecanico_id: int | None = None
) -> RecordatoriosVehiculoResponse:
    vehiculo = obtener_o_404(db, vehiculo_id, mecanico_id)
    if not _disponible(db, vehiculo.taller_id):
        return RecordatoriosVehiculoResponse(disponible=False)
    filas = db.scalars(
        _del_vehiculo(vehiculo_id)
        # Primero lo que falta avisar, por fecha; después lo ya avisado.
        .order_by(
            RecordatorioService.avisado_en.is_not(None), RecordatorioService.fecha,
            RecordatorioService.id,
        )
    )
    return RecordatoriosVehiculoResponse(
        disponible=True,
        contacto=canal_de_contacto(db, vehiculo),
        items=[RecordatorioServiceResponse.model_validate(f) for f in filas],
    )


def crear(
    db: Session, vehiculo_id: int, data: RecordatorioServiceCreate
) -> RecordatorioServiceResponse:
    vehiculo = obtener_o_404(db, vehiculo_id)
    if not _disponible(db, vehiculo.taller_id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Tu plan no incluye los recordatorios de service."
        )
    pendientes = db.scalars(
        _del_vehiculo(vehiculo_id).where(RecordatorioService.avisado_en.is_(None))
    ).all()
    if any(p.trabajo.lower() == data.trabajo.lower() and p.fecha == data.fecha for p in pendientes):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Ese recordatorio ya está programado.")
    if len(pendientes) >= MAXIMO_PENDIENTES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"El vehículo ya tiene {MAXIMO_PENDIENTES} recordatorios pendientes.",
        )
    fila = RecordatorioService(
        vehiculo_id=vehiculo.id, taller_id=vehiculo.taller_id, **data.model_dump()
    )
    db.add(fila)
    db.commit()
    db.refresh(fila)
    return RecordatorioServiceResponse.model_validate(fila)


def eliminar(db: Session, vehiculo_id: int, recordatorio_id: int) -> None:
    obtener_o_404(db, vehiculo_id)
    fila = db.scalar(_del_vehiculo(vehiculo_id).where(RecordatorioService.id == recordatorio_id))
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Recordatorio no encontrado")
    db.delete(fila)
    db.commit()
