from typing import Annotated

from fastapi import APIRouter, Body, Request

from app.api.v1.users import service
from app.core.dependencies import CurrentUser, DbSession
from app.core.ip import ip_cliente
from app.core.rate_limit import clave_por_usuario, limiter
from app.models.usuario import Usuario
from app.schemas.usuario import (
    ActivacionInfo,
    ActivacionRequest,
    CambioEmailConfirmacion,
    CambioEmailSolicitud,
    CambioPasswordRequest,
    LoginRequest,
    MessageResponse,
    PerfilUpdate,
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


@router.patch(
    "/me",
    response_model=UsuarioResponse,
    summary="Editar el perfil propio",
)
def actualizar_me(data: PerfilUpdate, current_user: CurrentUser, db: DbSession) -> Usuario:
    """Nombre y apellido de quien está autenticado (cualquier rol). Nada más: el correo
    se cambia con /auth/cambiar-email. En modo soporte no entra (es de solo lectura)."""
    return service.actualizar_perfil(db, current_user, data)


@router.post(
    "/cambiar-email/solicitar",
    response_model=MessageResponse,
    summary="Pedir el cambio de correo (paso 1)",
)
@limiter.limit("10/hour")
@limiter.limit("3/hour", key_func=clave_por_usuario)
def solicitar_cambio_email(
    request: Request, data: CambioEmailSolicitud, current_user: CurrentUser, db: DbSession
) -> MessageResponse:
    """Con la contraseña actual, manda un enlace al correo nuevo. Hasta confirmarlo, el
    correo viejo sigue siendo el válido. La respuesta no dice si el correo ya tiene cuenta."""
    return service.solicitar_cambio_email(db, current_user, data)


@router.post(
    "/cambiar-email/confirmar",
    response_model=MessageResponse,
    summary="Confirmar el cambio de correo (paso 2)",
)
@limiter.limit("10/minute")
def confirmar_cambio_email(
    request: Request, data: CambioEmailConfirmacion, db: DbSession
) -> MessageResponse:
    """Con el enlace del correo nuevo (no pide sesión: se abre desde el correo). Cambia el
    correo y cierra todas las sesiones."""
    return service.confirmar_cambio_email(db, data)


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
