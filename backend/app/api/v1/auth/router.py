from typing import Annotated

from fastapi import APIRouter, Body, Request

from app.api.v1.users import service
from app.core.dependencies import CurrentUser, DbSession
from app.core.ip import ip_cliente
from app.core.rate_limit import limiter
from app.models.usuario import Usuario
from app.schemas.usuario import (
    ActivacionInfo,
    ActivacionRequest,
    CambioPasswordRequest,
    LoginRequest,
    MessageResponse,
    TokenResponse,
    UsuarioResponse,
)

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Iniciar sesión",
)
@limiter.limit("5/minute")
def login(request: Request, data: LoginRequest, db: DbSession) -> TokenResponse:
    """Autentica con email y contraseña. Devuelve JWT + datos del usuario."""
    return service.authenticate(db, data, ip_cliente(request))


@router.get(
    "/me",
    response_model=UsuarioResponse,
    summary="Usuario autenticado",
)
def me(current_user: CurrentUser) -> Usuario:
    return current_user


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Cerrar sesión",
)
def logout(current_user: CurrentUser, db: DbSession) -> MessageResponse:
    """Invalida en el servidor los tokens del usuario (ver users.service.cerrar_sesion)."""
    service.cerrar_sesion(db, current_user)
    return MessageResponse(detail="Sesión cerrada")


@router.post(
    "/cambiar-password",
    response_model=TokenResponse,
    summary="Cambiar la contraseña propia",
)
@limiter.limit("5/minute")
def cambiar_password(
    request: Request, data: CambioPasswordRequest, current_user: CurrentUser, db: DbSession
) -> TokenResponse:
    """Pide la contraseña actual. Cierra las otras sesiones y devuelve un token nuevo."""
    return service.cambiar_password(db, current_user, data)


@router.post(
    "/activacion/info",
    response_model=ActivacionInfo,
    summary="Datos del cliente invitado",
)
@limiter.limit("5/minute")
def info_activacion(
    request: Request,
    token: Annotated[str, Body(embed=True, max_length=2048)],
    db: DbSession,
) -> ActivacionInfo:
    """Con el enlace del correo: devuelve los datos que el cliente tiene que confirmar.
    El token va en el cuerpo y no en la URL, así no queda en los logs del proxy."""
    return service.info_activacion(db, token)


@router.get(
    "/activacion",
    response_model=ActivacionInfo,
    summary="Datos del cliente invitado (obsoleto: usar POST /activacion/info)",
    deprecated=True,
)
@limiter.limit("5/minute")
def info_activacion_por_url(request: Request, token: str, db: DbSession) -> ActivacionInfo:
    """Compatibilidad con un frontend anterior: deja el token en los logs."""
    return service.info_activacion(db, token)


@router.post(
    "/activacion",
    response_model=TokenResponse,
    status_code=201,
    summary="Activar la cuenta del cliente",
)
@limiter.limit("5/minute")
def activar_cuenta(
    request: Request, data: ActivacionRequest, db: DbSession
) -> TokenResponse:
    """El cliente confirma sus datos y crea su contraseña. Devuelve la sesión iniciada."""
    return service.activar_cuenta(db, data)
