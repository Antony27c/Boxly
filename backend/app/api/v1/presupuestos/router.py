from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.api.v1.ordenes.service import orden_service
from app.api.v1.portal.repository import get_orden
from app.api.v1.presupuestos import service
from app.core.dependencies import ClienteUser, DbSession, PersonalUser, filtro_mecanico, require_roles
from app.models.usuario import RolUsuario, Usuario
from app.schemas.presupuesto import (
    ConsultaPresupuesto,
    PresupuestoPendiente,
    PresupuestoResponse,
    RespuestaEnTaller,
    RespuestaPresupuesto,
)

router = APIRouter(tags=["Presupuestos"])

MostradorUser = Annotated[
    Usuario, Depends(require_roles(RolUsuario.administrador, RolUsuario.recepcion))
]


@router.get(
    "/presupuestos/pendientes",
    response_model=list[PresupuestoPendiente],
    summary="Presupuestos sin respuesta y respuestas que nadie miró",
)
def pendientes(db: DbSession, _: MostradorUser) -> list[PresupuestoPendiente]:
    return service.pendientes(db)


@router.get(
    "/ordenes/{orden_id}/presupuestos",
    response_model=list[PresupuestoResponse],
    summary="Presupuestos de una orden (el mecánico los ve sin montos)",
)
def listar(orden_id: int, db: DbSession, usuario: PersonalUser) -> list[PresupuestoResponse]:
    orden_service.obtener_detalle_orden(db, orden_id, filtro_mecanico(usuario))
    return service.listar(db, orden_id, sin_dinero=usuario.rol == RolUsuario.mecanico)


@router.post(
    "/ordenes/{orden_id}/presupuestos",
    response_model=PresupuestoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Enviar el presupuesto al cliente",
)
def enviar(
    orden_id: int, db: DbSession, usuario: MostradorUser, tareas: BackgroundTasks
) -> PresupuestoResponse:
    return service.enviar(db, orden_id, usuario, tareas)


@router.post(
    "/ordenes/{orden_id}/presupuestos/{presupuesto_id}/anular",
    response_model=PresupuestoResponse,
    summary="Anular un presupuesto que espera respuesta",
)
def anular(
    orden_id: int, presupuesto_id: int, db: DbSession, usuario: MostradorUser
) -> PresupuestoResponse:
    return service.anular(db, orden_id, presupuesto_id, usuario)


@router.post(
    "/ordenes/{orden_id}/presupuestos/{presupuesto_id}/respuesta",
    response_model=PresupuestoResponse,
    summary="Anotar lo que el cliente contestó por teléfono o en el taller",
)
def responder_en_taller(
    orden_id: int, presupuesto_id: int, datos: RespuestaEnTaller, db: DbSession, usuario: MostradorUser
) -> PresupuestoResponse:
    return service.responder(db, orden_id, presupuesto_id, datos.decisiones, usuario, datos.medio)


@router.post(
    "/ordenes/{orden_id}/presupuestos/{presupuesto_id}/visto",
    response_model=PresupuestoResponse,
    summary="Marcar como vista la respuesta o la duda del cliente",
)
def marcar_visto(
    orden_id: int, presupuesto_id: int, db: DbSession, _: MostradorUser
) -> PresupuestoResponse:
    return service.marcar_visto(db, orden_id, presupuesto_id)


def _orden_propia(db: DbSession, usuario: Usuario, orden_id: int) -> None:
    """404 si la orden no es del cliente de la sesión."""
    if usuario.cliente_id is None or get_orden(db, usuario.cliente_id, orden_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Orden no encontrada")


@router.post(
    "/mis-ordenes/{orden_id}/presupuestos/{presupuesto_id}/respuesta",
    response_model=PresupuestoResponse,
    summary="El cliente responde el presupuesto",
)
def responder(
    orden_id: int, presupuesto_id: int, datos: RespuestaPresupuesto, db: DbSession, usuario: ClienteUser
) -> PresupuestoResponse:
    _orden_propia(db, usuario, orden_id)
    return service.responder(db, orden_id, presupuesto_id, datos.decisiones, usuario, "portal")


@router.post(
    "/mis-ordenes/{orden_id}/presupuestos/{presupuesto_id}/consulta",
    response_model=PresupuestoResponse,
    summary="El cliente manda una duda sobre el presupuesto",
)
def consultar(
    orden_id: int, presupuesto_id: int, datos: ConsultaPresupuesto, db: DbSession, usuario: ClienteUser
) -> PresupuestoResponse:
    _orden_propia(db, usuario, orden_id)
    return service.consultar(db, orden_id, presupuesto_id, datos.texto)
