from collections.abc import Callable, Generator
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errores import (
    CAMBIO_PASSWORD_OBLIGATORIO,
    SOPORTE_SIN_ACCESO,
    SOPORTE_SOLO_LECTURA,
    SUSCRIPCION_SOLO_LECTURA,
    SUSCRIPCION_SUSPENDIDA,
    TALLER_SUSPENDIDO,
    ErrorConCodigo,
)
from app.core.security import decode_access_token
from app.core.suscripcion import AL_DIA, GRACIA, SUSPENDIDA, estado_suscripcion, ruta_libre
from app.db.session import SIN_FILTRO_TALLER, SessionLocal, fijar_taller
from app.models.taller import AccesoSoporte, Taller
from app.models.usuario import ROLES_PERSONAL, RolUsuario, Usuario

bearer_scheme = HTTPBearer(auto_error=True)

# Métodos permitidos en modo soporte: el superadmin solo LEE el taller.
_METODOS_SOPORTE = {"GET", "HEAD", "OPTIONS"}


def get_db() -> Generator[Session, None, None]:
    """Dependencia de sesión DB. Pablo puede ajustar el engine en app.db.session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


def _a_utc(fecha: datetime) -> datetime:
    """Naive (SQLite) se asume UTC; aware se convierte a UTC."""
    if fecha.tzinfo is None:
        return fecha.replace(tzinfo=timezone.utc)
    return fecha.astimezone(timezone.utc)


def _acceso_vigente(db: Session, taller_id: int) -> bool:
    """¿El taller tiene un AccesoSoporte vigente para el superadmin?

    Se consulta sin filtro de taller porque la sesión todavía no tiene contexto
    (y aunque lo tuviera, el acceso a validar es justamente el que habilita el
    cambio de contexto).
    """
    ahora = datetime.now(timezone.utc)
    stmt = select(AccesoSoporte).where(
        AccesoSoporte.taller_id == taller_id,
        AccesoSoporte.revocado_en.is_(None),
    ).execution_options(**{SIN_FILTRO_TALLER: True})
    for acceso in db.scalars(stmt).all():
        if _a_utc(acceso.desde) <= ahora < _a_utc(acceso.hasta):
            return True
    return False


def _taller_soporte(request: Request, db: Session, user: Usuario) -> int | None:
    """Valida el modo soporte y devuelve el taller_id autorizado.

    Solo aplica al superadmin con header ``X-Taller-Soporte: <id>``; para
    cualquier otro usuario el header se ignora por completo (no cambia de
    taller ni dispara enmascarado). Sin acceso vigente o método de escritura:
    403 del contrato (docs/Plataforma.md, P2).
    """
    if user.rol != RolUsuario.superadmin:
        return None
    header = request.headers.get("x-taller-soporte")
    if not header:
        return None
    try:
        taller_id = int(header.strip())
    except ValueError:
        taller_id = -1
    if not _acceso_vigente(db, taller_id):
        raise ErrorConCodigo(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El taller no te dio acceso de soporte",
            codigo=SOPORTE_SIN_ACCESO,
        )
    if request.method not in _METODOS_SOPORTE:
        raise ErrorConCodigo(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El modo soporte es de solo lectura",
            codigo=SOPORTE_SOLO_LECTURA,
        )
    return taller_id


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    request: Request,
) -> Usuario:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No se pudo validar las credenciales",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        uid = int(user_id)
        # Token sin "tv" se trata como versión 0.
        token_version = payload.get("tv") or 0
    except (ValueError, TypeError):
        raise credentials_exception from None

    user = db.get(Usuario, uid)
    if user is None or not user.activo or user.token_version != token_version:
        raise credentials_exception
    _exigir_cambio_de_password(request, user)
    if user.taller_id is not None:
        taller = db.get(Taller, user.taller_id)
        if taller is None or not taller.activo:
            raise ErrorConCodigo(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="El taller está suspendido. Comunicate con Boxly.",
                codigo=TALLER_SUSPENDIDO,
            )
        _verificar_suscripcion(request, user, taller)
    # Modo soporte: el superadmin opera DENTRO del taller que le dio acceso
    # (solo lectura). Marca la request para auditoría y enmascarado.
    taller_soporte = _taller_soporte(request, db, user)
    if taller_soporte is not None:
        fijar_taller(db, taller_soporte)
        request.state.soporte = True
        return user
    # Desde acá cada consulta de la request queda limitada al taller del usuario
    # (None = plataforma: el superadmin no ve datos de ningún taller).
    fijar_taller(db, user.taller_id)
    return user


_METODOS_LECTURA = {"GET", "HEAD", "OPTIONS"}

# Lo único que puede hacer quien tiene que cambiar la contraseña temporal.
_RUTAS_CON_PASSWORD_TEMPORAL = {
    ("GET", "/api/v1/auth/me"),
    ("POST", "/api/v1/auth/cambiar-password"),
    ("POST", "/api/v1/auth/logout"),
}


def _exigir_cambio_de_password(request: Request, user: Usuario) -> None:
    """Con ``debe_cambiar_password`` (entró con una clave temporal) la API solo
    deja ver el perfil, cambiar la clave y salir: la temporal no sirve para
    trabajar, aunque alguien más la haya visto."""
    if not user.debe_cambiar_password:
        return
    if (request.method, request.url.path) in _RUTAS_CON_PASSWORD_TEMPORAL:
        return
    raise ErrorConCodigo(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Tenés que cambiar la contraseña temporal antes de seguir.",
        codigo=CAMBIO_PASSWORD_OBLIGATORIO,
    )


# Detalle de cada 403 del bloqueo por suscripción: no cambia (el frontend lo
# sigue mostrando igual); el código estable viaja aparte en ``codigo`` (Q4).
_DETALLE_BLOQUEO = {
    SUSCRIPCION_SUSPENDIDA: "La suscripción del taller está vencida",
    SUSCRIPCION_SOLO_LECTURA: (
        "El taller está en solo lectura por falta de pago de la suscripción"
    ),
}


def _es_ruta_auth(ruta: str) -> bool:
    """``/api/v1/auth`` exacto o colgando de él (login, me, logout)."""
    return ruta == "/api/v1/auth" or ruta.startswith("/api/v1/auth/")


def _es_baja_de_personal(metodo: str, ruta: str) -> bool:
    """Listar usuarios o dar de baja uno (``DELETE /users/{id}``, soft delete).

    Es la salida de un taller con más personal que el plan que quiere pagar
    (p. ej. una demo de Pro vencida con 4 personas que pasa a Esencial): sin
    esto, en solo lectura o suspendido no podía desactivar a nadie y la única
    salida era pagar el plan grande. Solo baja: crear o reactivar sigue
    bloqueado."""
    if ruta == "/api/v1/users":
        return metodo == "GET"
    resto = ruta.removeprefix("/api/v1/users/")
    return metodo == "DELETE" and resto != ruta and resto.isdigit()


def _decision_suscripcion(
    estado: str, *, libre: bool, es_admin: bool, es_lectura: bool
) -> str | None:
    """Tabla de decisión del bloqueo por suscripción (docs/Suscripciones.md
    y docs/Oferta.md). Devuelve el código del 403 o None si la request pasa.

    | estado        | ruta libre | admin | método    | resultado   |
    | -------------- | ---------- | ----- | --------- | ----------- |
    | al_dia/gracia  | cualquiera | *     | *         | pasa        |
    | suspendida     | sí         | sí    | *         | pasa        |
    | suspendida     | sí         | no    | *         | suspendida  |
    | suspendida     | no         | *     | *         | suspendida  |
    | solo_lectura   | sí         | *     | *         | pasa        |
    | solo_lectura   | no         | *     | lectura   | pasa        |
    | solo_lectura   | no         | *     | escritura | solo_lectura|
    """
    if estado in (AL_DIA, GRACIA):
        return None
    if estado == SUSPENDIDA:
        return None if (libre and es_admin) else SUSCRIPCION_SUSPENDIDA
    # Queda solo_lectura: las rutas libres y las lecturas pasan; el resto corta.
    return None if (libre or es_lectura) else SUSCRIPCION_SOLO_LECTURA


def _verificar_suscripcion(request: Request, user: Usuario, taller: Taller) -> None:
    """Corta según el estado de pago de la suscripción (docs/Suscripciones.md
    y docs/Oferta.md).

    solo_lectura: nadie del taller escribe. suspendida: solo el administrador, y
    solo para pagar. Las rutas de suscripción, login y términos quedan libres;
    para el administrador también la baja de personal (``_es_baja_de_personal``).
    """
    # Login, /auth/me y logout andan siempre: si no, el frontend desloguea al
    # personal del taller suspendido en cada recarga.
    if _es_ruta_auth(request.url.path):
        return
    es_admin = user.rol == RolUsuario.administrador
    codigo = _decision_suscripcion(
        estado_suscripcion(
            taller.suscripcion_vence_en, tipo_acceso=taller.tipo_acceso
        ),
        libre=ruta_libre(request.url.path)
        or (es_admin and _es_baja_de_personal(request.method, request.url.path)),
        es_admin=es_admin,
        es_lectura=request.method in _METODOS_LECTURA,
    )
    if codigo is None:
        return
    raise ErrorConCodigo(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=_DETALLE_BLOQUEO[codigo],
        codigo=codigo,
    )


CurrentUser = Annotated[Usuario, Depends(get_current_user)]


def require_roles(*roles: RolUsuario) -> Callable[..., Usuario]:
    allowed = set(roles)

    def _checker(current_user: CurrentUser, request: Request) -> Usuario:
        # El superadmin NO pasa los controles del taller: opera la plataforma y no
        # ve datos de clientes salvo con acceso de soporte (docs/Plataforma.md).
        # En modo soporte la request "es" un administrador del taller.
        efectivo = (
            RolUsuario.administrador
            if getattr(request.state, "soporte", False)
            else current_user.rol
        )
        if efectivo not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tenés permisos para esta acción",
            )
        return current_user

    return _checker


PersonalUser = Annotated[Usuario, Depends(require_roles(*ROLES_PERSONAL))]
SuperAdminUser = Annotated[Usuario, Depends(require_roles(RolUsuario.superadmin))]
ClienteUser = Annotated[Usuario, Depends(require_roles(RolUsuario.cliente))]


def filtro_mecanico(usuario: Usuario) -> int | None:
    return usuario.id if usuario.rol == RolUsuario.mecanico else None
