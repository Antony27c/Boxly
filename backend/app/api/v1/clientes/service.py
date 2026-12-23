import logging
from functools import partial

import anyio
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.clientes import repository
from app.api.v1.telegram.service import borrar_vinculo_de_cliente
from app.api.v1.users import repository as users_repository
from app.api.v1.users import service as users_service
from app.core.config import get_settings
from app.core.email import enviar_invitacion_portal
from app.core.marca import con_marca
from app.core.security import create_invitation_token
from app.db.session import SessionLocal, fijar_taller
from app.schemas.cliente import ClienteCreate, ClienteResponse, ClienteUpdate
from app.schemas.usuario import MessageResponse

logger = logging.getLogger(__name__)


def _to_response(cliente) -> ClienteResponse:
    return ClienteResponse.model_validate(cliente)


def _get_or_404(db: Session, cliente_id: int, mecanico_id: int | None = None):
    cliente = repository.get_by_id(db, cliente_id)
    if cliente is None or (
        mecanico_id is not None
        and not repository.tiene_orden_del_mecanico(db, cliente_id, mecanico_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado",
        )
    return cliente


def list_clientes(
    db: Session,
    *,
    q: str | None = None,
    mecanico_id: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[list[ClienteResponse], int]:
    clientes, total = repository.list_clientes(
        db, q=q, mecanico_id=mecanico_id, limit=limit, offset=offset
    )
    cantidades = repository.contar_vehiculos(
        db, [c.id for c in clientes], mecanico_id=mecanico_id
    )
    respuestas = [_to_response(c) for c in clientes]
    for respuesta in respuestas:
        respuesta.cantidad_vehiculos = cantidades.get(respuesta.id, 0)
    return respuestas, total


def get_cliente(
    db: Session, cliente_id: int, mecanico_id: int | None = None
) -> ClienteResponse:
    return _to_response(_get_or_404(db, cliente_id, mecanico_id))


def create_cliente(db: Session, data: ClienteCreate) -> ClienteResponse:
    payload = data.model_dump()
    payload["dni"] = payload["dni"].strip()
    if repository.get_by_dni(db, payload["dni"]):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un cliente con ese DNI/CUIT.",
        )
    cliente = repository.create(db, payload)
    if get_settings().cliente_password_dni:
        users_service.crear_cuenta_con_dni(db, cliente)
        db.refresh(cliente)
    return _to_response(cliente)


def update_cliente(db: Session, cliente_id: int, data: ClienteUpdate) -> ClienteResponse:
    cliente = _get_or_404(db, cliente_id)

    payload = data.model_dump(exclude_unset=True)
    if "dni" in payload:
        dni = payload["dni"].strip()
        repetido = repository.get_by_dni(db, dni)
        if repetido and repetido.id != cliente.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un cliente con ese DNI/CUIT.",
            )
        payload["dni"] = dni

    return _to_response(repository.update(db, cliente, payload))


def delete_cliente(db: Session, cliente_id: int) -> None:
    cliente = _get_or_404(db, cliente_id)

    relacionados = repository.contar_relacionados(db, cliente.id)
    if relacionados["vehiculos"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar: el cliente tiene vehículos asociados.",
        )
    if relacionados["ordenes"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar: el cliente tiene órdenes asociadas.",
        )
    if relacionados["usuarios"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar: el cliente tiene un usuario de acceso.",
        )
    borrar_vinculo_de_cliente(db, cliente)
    repository.delete(db, cliente)


def _enviar_invitacion(db: Session, cliente_id: int):
    """Valida y manda la invitación. Devuelve el resultado del envío."""
    cliente = _get_or_404(db, cliente_id)
    if not cliente.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El cliente no tiene un correo cargado.",
        )
    if users_repository.get_by_cliente_id(db, cliente.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El cliente ya activó su cuenta.",
        )
    if users_repository.get_by_email(db, cliente.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese correo ya pertenece a otro usuario del sistema.",
        )
    enlace = (
        # En el fragmento (#): el navegador no lo manda al servidor y no queda en los logs.
        f"{get_settings().frontend_url.rstrip('/')}/activar"
        f"#token={create_invitation_token(cliente.id, cliente.email)}"
    )
    return anyio.from_thread.run(
        partial(enviar_invitacion_portal, **con_marca(db, cliente.taller_id)),
        cliente.email, f"{cliente.nombre} {cliente.apellido}", enlace,
    )


def invitar_al_portal(db: Session, cliente_id: int) -> MessageResponse:
    """Botón "Invitar al portal": el administrador ve enseguida si el correo salió."""
    envio = _enviar_invitacion(db, cliente_id)
    if envio.resultado != "enviado":
        logger.exception(
            "No se pudo enviar la invitación al portal del cliente %s: %s",
            cliente_id,
            envio.error,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo enviar el correo de invitación. Revisá la configuración de email.",
        )
    return MessageResponse(detail="Invitación enviada.")


def invitar_en_segundo_plano(cliente_id: int) -> None:
    """Al dar de alta un cliente con correo: invitación automática, sin frenar la respuesta."""
    with SessionLocal() as db:
        try:
            # La sesión nueva no tiene taller: se fija el del cliente para que
            # cualquier fila que se cree caiga en su taller (docs/Plataforma.md).
            cliente = repository.get_by_id(db, cliente_id)
            if cliente is not None:
                fijar_taller(db, cliente.taller_id)
            _enviar_invitacion(db, cliente_id)
        except HTTPException:
            return
