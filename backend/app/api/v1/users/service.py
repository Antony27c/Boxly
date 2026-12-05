import logging
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial

import anyio.from_thread
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.suscripcion.service import personal_activo
from app.api.v1.users import repository
from app.core.config import get_settings
from app.core.email import (
    ResultadoEnvio,
    enviar_aviso_cambio_email,
    enviar_aviso_email_en_uso,
    enviar_confirmacion_cambio_email,
)
from app.core.errores import LIMITE_PERSONAL, ErrorConCodigo
from app.core.rate_limit import intentos_cambio_password, intentos_login
from app.core.security import (
    CAMBIO_EMAIL_MINUTOS,
    create_access_token,
    create_email_change_token,
    decode_email_change_token,
    decode_invitation_token,
    hash_password,
    verify_password,
)
from app.core.suscripcion import reservar_cupo
from app.db.session import CLAVE_TALLER, fijar_taller
from app.models import Plan, Taller
from app.models.cliente import Cliente
from app.models.usuario import ROLES_PERSONAL, RolUsuario, Usuario
from app.schemas.paginacion import ParametrosPagina
from app.schemas.usuario import (
    ActivacionInfo,
    ActivacionRequest,
    CambioEmailConfirmacion,
    CambioEmailSolicitud,
    CambioPasswordRequest,
    LoginRequest,
    MecanicoResponse,
    MessageResponse,
    PerfilUpdate,
    TokenResponse,
    UsuarioCreate,
    UsuarioResponse,
    UsuarioUpdate,
)

logger = logging.getLogger(__name__)

# Hash bcrypt de una contraseña cualquiera: cuando el email no existe se verifica
# contra este para que la respuesta tarde lo mismo y no se pueda enumerar usuarios.
_HASH_DUMMY = "$2b$12$D5nmqropdACIU8iLQjEjGewyaEd1qk.04sX1PfmTKXgcR0AwcpDzC"

# El superadmin es de la plataforma: nadie del taller puede crearlo ni asignarlo
# (docs/Plataforma.md, P1).
_MSG_SIN_SUPERADMIN = "No se puede crear ni asignar el rol superadmin"


def _to_response(user: Usuario) -> UsuarioResponse:
    return UsuarioResponse.model_validate(user)


def _sesion(user: Usuario) -> TokenResponse:
    """JWT nuevo con el token_version actual del usuario, más sus datos."""
    token = create_access_token(
        subject=user.id,
        extra_claims={"rol": user.rol.value, "email": user.email},
        token_version=user.token_version,
    )
    return TokenResponse(access_token=token, usuario=_to_response(user))


def _validar_cliente(
    db: Session,
    rol: RolUsuario,
    cliente_id: int | None,
    user_id: int | None = None,
) -> int | None:
    if rol != RolUsuario.cliente:
        if cliente_id is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solo los usuarios con rol cliente se vinculan a un cliente",
            )
        return None
    if cliente_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Un usuario con rol cliente necesita el cliente_id",
        )
    if db.get(Cliente, cliente_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente no encontrado",
        )
    existente = repository.get_by_cliente_id(db, cliente_id)
    if existente and existente.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese cliente ya tiene un usuario de acceso",
        )
    return cliente_id


def crear_cuenta_con_dni(db: Session, cliente: Cliente) -> Usuario | None:
    """SOLO DEMO: cuenta del cliente con su DNI/CUIT como contraseña (ver cliente_password_dni)."""
    if not cliente.email:
        return None
    if repository.get_by_cliente_id(db, cliente.id) or repository.get_by_email(db, cliente.email):
        return None
    return repository.create(
        db,
        nombre=cliente.nombre,
        apellido=cliente.apellido,
        email=cliente.email,
        password_hash=hash_password(cliente.dni.strip()),
        rol=RolUsuario.cliente,
        cliente_id=cliente.id,
        # Explícito: el login y la activación corren sin contexto de taller.
        taller_id=cliente.taller_id,
    )


def authenticate(db: Session, data: LoginRequest, ip: str | None = None) -> TokenResponse:
    if intentos_login.bloqueado(data.email, ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Demasiados intentos fallidos con este correo. "
                f"Probá de nuevo en {intentos_login.VENTANA_MINUTOS} minutos."
            ),
        )
    user = repository.get_by_email(db, data.email)
    if user is None and get_settings().cliente_password_dni:
        # Cliente que todavía no tiene cuenta: la primera vez entra con su correo y su DNI.
        # El mismo correo puede ser cliente en varios talleres: el DNI decide cuál.
        # Si coincide en más de uno no se sabe de qué taller es y no se crea nada.
        candidatos = [
            c for c in repository.clientes_por_email(db, data.email)
            if data.password == c.dni.strip()
        ]
        if len(candidatos) == 1:
            user = crear_cuenta_con_dni(db, candidatos[0])
    # verify_password corre siempre (contra el hash real o el dummy): si el email
    # no existe la demora es la misma y no se puede saber qué correos están dados
    # de alta. El error es idéntico en ambos casos.
    hash_a_verificar = user.password_hash if user is not None else _HASH_DUMMY
    password_ok = verify_password(data.password, hash_a_verificar)
    if user is None or not password_ok:
        intentos_login.registrar_fallo(data.email, ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.activo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario deshabilitado",
        )
    intentos_login.limpiar(data.email, ip)
    return _sesion(user)


def cerrar_sesion(db: Session, user: Usuario) -> None:
    """Logout del lado del servidor: sube token_version y todos los JWT emitidos
    hasta ahora dejan de valer (en todos los dispositivos del usuario). Un
    logout por token (lista de jti revocados) necesitaría una tabla nueva; con
    tokens de 60 minutos y un solo dispositivo por persona en el uso normal, no
    compensa."""
    repository.update(db, user, {"token_version": user.token_version + 1})


def _verificar_password_actual(user: Usuario, password: str) -> None:
    """Pide la contraseña actual para las acciones sensibles de la cuenta (cambiar
    la clave, cambiar el correo). Es el mismo secreto, así que todas comparten el
    contador por usuario: con un token robado no se suman intentos probando por
    cada ruta. Una clave correcta limpia el contador."""
    clave = str(user.id)
    if intentos_cambio_password.bloqueado(clave):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Demasiados intentos con la contraseña actual. "
                f"Probá de nuevo en {intentos_cambio_password.VENTANA_MINUTOS} minutos."
            ),
        )
    if not verify_password(password, user.password_hash):
        intentos_cambio_password.registrar_fallo(clave)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual no es correcta.",
        )
    intentos_cambio_password.limpiar(clave)


def cambiar_password(db: Session, user: Usuario, data: CambioPasswordRequest) -> TokenResponse:
    """Cambio de la clave propia (personal y clientes). Pide la actual, sube
    token_version (las otras sesiones se cierran), limpia el cambio obligatorio
    y devuelve un token nuevo para la sesión que hizo el cambio."""
    _verificar_password_actual(user, data.password_actual)
    if data.password_nueva == data.password_actual:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña nueva tiene que ser distinta de la actual.",
        )
    user = repository.update(
        db,
        user,
        {
            "password_hash": hash_password(data.password_nueva),
            "token_version": user.token_version + 1,
            "debe_cambiar_password": False,
        },
    )
    return _sesion(user)


def actualizar_perfil(db: Session, user: Usuario, data: PerfilUpdate) -> Usuario:
    """El usuario edita su propio nombre y apellido (el esquema ya los limpia y
    rechaza cualquier otro campo). El correo va por ``solicitar_cambio_email``.
    No toca ``token_version``: la sesión sigue abierta."""
    return repository.update(db, user, data.model_dump(exclude_unset=True))


# Misma respuesta con el correo libre y con el correo ya en uso: no delata qué cuentas existen.
_MSG_CAMBIO_EMAIL = (
    "Si el correo puede usarse, te enviamos un enlace para confirmarlo. "
    f"Revisá tu bandeja: el enlace vale {CAMBIO_EMAIL_MINUTOS} minutos."
)
_ENLACE_CAMBIO_EMAIL_INVALIDO = (
    "El enlace venció o no es válido. Pedí el cambio de correo de nuevo desde tu perfil."
)


def _enviar(funcion, *args) -> ResultadoEnvio:
    return anyio.from_thread.run(partial(funcion, *args))


def solicitar_cambio_email(
    db: Session, user: Usuario, data: CambioEmailSolicitud
) -> MessageResponse:
    """Paso 1: con la contraseña actual, manda el enlace de confirmación al correo
    NUEVO y avisa al viejo. No cambia nada hasta que se confirme (paso 2).

    Si el correo nuevo ya tiene cuenta la respuesta es la misma y el correo que
    sale (a ese dueño) avisa del intento: así quien pide no puede averiguar qué
    correos existen, ni por el mensaje ni por la demora (en ambos casos salen
    dos correos). Si el correo no sale, 502 igual en los dos casos."""
    _verificar_password_actual(user, data.password_actual)
    nuevo = data.email_nuevo.lower().strip()
    if nuevo == user.email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ese ya es el correo de tu cuenta.",
        )
    enlace = None
    if repository.email_existe(db, nuevo):
        envio = _enviar(enviar_aviso_email_en_uso, nuevo)
    else:
        enlace = (
            # En el fragmento (#): no llega al servidor ni queda en los logs del proxy.
            f"{get_settings().frontend_url.rstrip('/')}/confirmar-email"
            f"#token={create_email_change_token(user.id, nuevo, user.token_version)}"
        )
        envio = _enviar(
            enviar_confirmacion_cambio_email,
            nuevo, f"{user.nombre} {user.apellido}", enlace, CAMBIO_EMAIL_MINUTOS,
        )
    if envio.resultado == "omitido" and get_settings().es_dev_explicito:
        # ENVIRONMENT=dev explícito y sin correo configurado: el enlace queda en el log para probar el flujo.
        logger.warning(
            "Correo sin configurar (dev): cambio de correo de %s a %s: %s", user.email, nuevo, enlace
        )
    elif envio.resultado != "enviado":
        logger.error(
            "No se pudo enviar el correo del cambio de correo del usuario %s: %s", user.id, envio.error
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo enviar el correo de confirmación; no se hizo ningún cambio. "
            "Revisá la configuración de email.",
        )
    # Aviso al correo viejo: si falla no frena el trámite (el nuevo ya salió).
    aviso = _enviar(enviar_aviso_cambio_email, user.email, user.nombre, nuevo)
    if aviso.resultado == "fallido":
        logger.error("No se pudo avisar al correo anterior del usuario %s: %s", user.id, aviso.error)
    return MessageResponse(detail=_MSG_CAMBIO_EMAIL)


def confirmar_cambio_email(db: Session, data: CambioEmailConfirmacion) -> MessageResponse:
    """Paso 2: con el enlace del correo nuevo cambia el correo y cierra las sesiones.

    El token está atado al usuario, al correo nuevo y a su ``token_version``:
    vencido, de otro propósito o ya usado (la confirmación sube la versión) da
    el mismo 400. Se vuelve a chequear que el correo siga libre. Si el usuario es
    un cliente del portal, el correo de su ficha de Cliente se actualiza igual:
    el taller lo usa para avisarle de sus órdenes y tiene que ser el que
    confirmó. La ficha se busca dentro del taller del usuario."""
    invalido = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail=_ENLACE_CAMBIO_EMAIL_INVALIDO
    )
    try:
        payload = decode_email_change_token(data.token)
        user = db.get(Usuario, int(payload["sub"]))
        nuevo = payload["email_nuevo"]
    except (ValueError, KeyError):
        raise invalido from None
    if user is None or not user.activo or user.token_version != payload.get("tv"):
        raise invalido
    if repository.email_existe(db, nuevo, excluir_id=user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese correo ya está en uso por otra cuenta. Elegí otro desde tu perfil.",
        )
    user.email = nuevo
    user.token_version += 1
    if user.cliente_id is not None:
        fijar_taller(db, user.taller_id)
        cliente = db.get(Cliente, user.cliente_id)
        if cliente is not None and cliente.taller_id == user.taller_id:
            cliente.email = nuevo
    try:
        db.commit()
    except IntegrityError:
        # Otra cuenta tomó el correo entre el chequeo y el commit.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese correo ya está en uso por otra cuenta. Elegí otro desde tu perfil.",
        ) from None
    return MessageResponse(detail="Correo actualizado. Iniciá sesión con el correo nuevo.")


def _cliente_de_invitacion(db: Session, token: str) -> Cliente:
    enlace_invalido = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="El enlace venció o no es válido. Pedile al taller que te envíe otra invitación.",
    )
    try:
        payload = decode_invitation_token(token)
        cliente = db.get(Cliente, int(payload["sub"]))
    except (ValueError, KeyError):
        raise enlace_invalido from None
    # El correo del enlace tiene que seguir siendo el del cliente (si el taller lo cambió, vale el nuevo).
    if cliente is None or not cliente.email or cliente.email.lower() != payload.get("email"):
        raise enlace_invalido
    if repository.get_by_cliente_id(db, cliente.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esta cuenta ya fue activada. Iniciá sesión con tu correo y contraseña.",
        )
    if repository.get_by_email(db, cliente.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese correo ya está en uso por otra cuenta. Contactá al taller.",
        )
    return cliente


def info_activacion(db: Session, token: str) -> ActivacionInfo:
    cliente = _cliente_de_invitacion(db, token)
    return ActivacionInfo(
        nombre=cliente.nombre,
        apellido=cliente.apellido,
        email=cliente.email,
        dni=f"{'•' * max(len(cliente.dni) - 3, 0)}{cliente.dni[-3:]}",
    )


def activar_cuenta(db: Session, data: ActivacionRequest) -> TokenResponse:
    """El cliente confirma sus datos, elige su contraseña y queda con la sesión iniciada."""
    if not data.confirmo_datos:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tenés que confirmar que tus datos son correctos.",
        )
    cliente = _cliente_de_invitacion(db, data.token)
    user = repository.create(
        db,
        nombre=cliente.nombre,
        apellido=cliente.apellido,
        email=cliente.email,
        password_hash=hash_password(data.password),
        rol=RolUsuario.cliente,
        cliente_id=cliente.id,
        # Explícito: el login y la activación corren sin contexto de taller.
        taller_id=cliente.taller_id,
    )
    return _sesion(user)


def _exigir_sin_superadmin(rol: RolUsuario | None) -> None:
    if rol == RolUsuario.superadmin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=_MSG_SIN_SUPERADMIN,
        )


def _exigir_cupo_personal(db: Session, taller_id: int | None) -> None:
    """Límite de personal del plan del taller (docs/Suscripciones.md, S1):
    crear o reactivar personal por encima de ``max_personal`` → 409.
    Las cuentas de cliente no cuentan y ``max_personal`` null no limita.
    Con un plan elegido para el próximo período rige el más restrictivo de los
    dos: si no, se sumaba personal con el plan grande y se pagaba el chico."""
    if taller_id is None:
        return
    taller = db.get(Taller, taller_id)
    codigos = (
        {taller.plan_codigo, taller.plan_proximo_codigo} - {None} if taller is not None else set()
    )
    planes = [p for p in (db.get(Plan, c) for c in codigos) if p and p.max_personal is not None]
    plan = min(planes, key=lambda p: p.max_personal, default=None)
    if plan is None:
        return
    if personal_activo(db, taller_id) >= plan.max_personal:
        raise ErrorConCodigo(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Tu plan permite hasta {plan.max_personal} usuarios del personal. "
                "Pasá a un plan mayor para sumar más."
            ),
            codigo=LIMITE_PERSONAL,
        )


@contextmanager
def _cupo_reservado(db: Session, taller_id: int | None) -> Iterator[None]:
    """Reserva el cupo de personal del taller hasta el commit (ver
    ``reservar_cupo``). Hay que envolver el conteo Y el commit
    (repository.create/update commitean)."""
    if taller_id is not None:
        reservar_cupo(db, taller_id)
    yield


def _validar_no_ultimo_admin(db: Session, user: Usuario, payload: dict) -> None:
    """No se puede dejar el taller sin administrador activo: ni desactivándolo
    ni cambiándole el rol (docs/Plataforma.md, P1). El filtro de taller ya
    limita el conteo a los administradores del taller del actor."""
    if user.rol != RolUsuario.administrador or not user.activo:
        return
    pierde_admin = payload.get("activo") is False or (
        payload.get("rol") is not None and payload["rol"] != RolUsuario.administrador
    )
    if pierde_admin and repository.contar_administradores_activos(db) <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tiene que quedar al menos un administrador activo en el taller",
        )


def create_usuario(db: Session, data: UsuarioCreate, actor: Usuario) -> UsuarioResponse:
    _exigir_sin_superadmin(data.rol)
    if repository.email_existe(db, data.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese email",
        )
    cliente_id = _validar_cliente(db, data.rol, data.cliente_id)
    # El hash va afuera del lock: es lo lento del alta.
    password_hash = hash_password(data.password)
    ocupa_cupo = data.rol in ROLES_PERSONAL
    taller_id = db.info.get(CLAVE_TALLER)
    with _cupo_reservado(db, taller_id if ocupa_cupo else None):
        if ocupa_cupo:
            _exigir_cupo_personal(db, taller_id)
        user = repository.create(
            db,
            nombre=data.nombre,
            apellido=data.apellido,
            email=data.email,
            password_hash=password_hash,
            rol=data.rol,
            cliente_id=cliente_id,
        )
    return _to_response(user)


def list_usuarios(
    db: Session,
    *,
    solo_activos: bool | None = None,
    rol: RolUsuario | None = None,
    pagina: ParametrosPagina | None = None,
) -> tuple[list[UsuarioResponse], int]:
    users = repository.list_usuarios(
        db, solo_activos=solo_activos, rol=rol, pagina=pagina
    )
    total = repository.contar_usuarios(db, solo_activos=solo_activos, rol=rol)
    return [_to_response(u) for u in users], total


def get_usuario(db: Session, user_id: int) -> UsuarioResponse:
    user = repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )
    return _to_response(user)


def update_usuario(
    db: Session, user_id: int, data: UsuarioUpdate, actor: Usuario
) -> UsuarioResponse:
    user = repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )

    payload = data.model_dump(exclude_unset=True)

    if payload.get("activo") is False and actor.id == user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No podés desactivar tu propio usuario",
        )

    _exigir_sin_superadmin(payload.get("rol"))
    _validar_no_ultimo_admin(db, user, payload)

    # Reactivar personal (o pasar a un rol del personal estando activo) ocupa
    # un lugar del plan: si ya contaba, no gasta cupo nuevo.
    rol_nuevo = payload.get("rol") or user.rol
    activo_nuevo = payload.get("activo", user.activo)
    ya_contaba = user.rol in ROLES_PERSONAL and user.activo
    ocupa_cupo = rol_nuevo in ROLES_PERSONAL and activo_nuevo and not ya_contaba

    if "email" in payload:
        email = payload["email"].lower().strip()
        if repository.email_existe(db, email, excluir_id=user.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un usuario con ese email",
            )
        payload["email"] = email

    if "rol" in payload or "cliente_id" in payload:
        rol = payload.get("rol") or user.rol
        actual = user.cliente_id if rol == RolUsuario.cliente else None
        payload["cliente_id"] = _validar_cliente(
            db, rol, payload.get("cliente_id", actual), user.id
        )

    if "password" in payload:
        payload["password_hash"] = hash_password(payload.pop("password"))
        # Invalida los tokens emitidos antes del cambio de contraseña.
        payload["token_version"] = user.token_version + 1
        # La clave que pone el admin a otra persona es temporal: la tiene que cambiar.
        payload["debe_cambiar_password"] = actor.id != user.id

    if "nombre" in payload and isinstance(payload["nombre"], str):
        payload["nombre"] = payload["nombre"].strip()
    if "apellido" in payload and isinstance(payload["apellido"], str):
        payload["apellido"] = payload["apellido"].strip()

    # El cupo se controla al final, con el lock tomado hasta el commit.
    with _cupo_reservado(db, user.taller_id if ocupa_cupo else None):
        if ocupa_cupo:
            _exigir_cupo_personal(db, user.taller_id)
        updated = repository.update(db, user, payload)
    return _to_response(updated)


def delete_usuario(db: Session, user_id: int, actor: Usuario) -> UsuarioResponse:
    user = repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado",
        )
    if actor.id == user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No podés desactivar tu propio usuario",
        )
    _validar_no_ultimo_admin(db, user, {"activo": False})
    return _to_response(repository.soft_delete(db, user))

def list_mecanicos(db: Session) -> list[MecanicoResponse]:
    users= repository.list_usuarios(db, solo_activos=True, rol=RolUsuario.mecanico)
    return [MecanicoResponse.model_validate(u) for u in users]