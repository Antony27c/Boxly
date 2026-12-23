from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.v1.recordatorios_service import service
from app.core.dependencies import DbSession, PersonalUser, filtro_mecanico, require_roles
from app.models.usuario import RolUsuario, Usuario
from app.schemas.recordatorio_service import (
    RecordatorioServiceCreate,
    RecordatorioServiceResponse,
    RecordatoriosVehiculoResponse,
)
from app.schemas.usuario import MessageResponse

router = APIRouter(prefix="/vehiculos/{vehiculo_id}/recordatorios", tags=["Recordatorios de service"])

MostradorUser = Annotated[
    Usuario, Depends(require_roles(RolUsuario.administrador, RolUsuario.recepcion))
]


@router.get("", response_model=RecordatoriosVehiculoResponse, summary="Próximos services del vehículo")
def listar(vehiculo_id: int, db: DbSession, usuario: PersonalUser) -> RecordatoriosVehiculoResponse:
    return service.listar(db, vehiculo_id, filtro_mecanico(usuario))


@router.post(
    "",
    response_model=RecordatorioServiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Programar el próximo service",
)
def crear(
    vehiculo_id: int, data: RecordatorioServiceCreate, db: DbSession, _: MostradorUser
) -> RecordatorioServiceResponse:
    return service.crear(db, vehiculo_id, data)


@router.delete("/{recordatorio_id}", response_model=MessageResponse, summary="Quitar un recordatorio")
def eliminar(
    vehiculo_id: int, recordatorio_id: int, db: DbSession, _: MostradorUser
) -> MessageResponse:
    service.eliminar(db, vehiculo_id, recordatorio_id)
    return MessageResponse(detail="Recordatorio eliminado")
