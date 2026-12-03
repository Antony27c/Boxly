import logging
import secrets
import string
from datetime import datetime, timezone
from functools import partial

import anyio
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.plataforma_suscripciones import acceso as acceso_taller
from app.api.v1.plataforma_talleres import repository
from app.api.v1.suscripcion.service import estado_del_taller
from app.api.v1.users import repository as users_repository
from app.core.config import get_settings
from app.core.email import enviar_password_temporal
from app.core.security import hash_password
from app.db.session import fijar_taller
from app.models import AccesoSoporte, ConfiguracionTaller, Plan, Taller, Usuario
from app.models.usuario import RolUsuario
from app.schemas.paginacion import ParametrosPagina
from app.schemas.plataforma import (
    AccesoSoporteResponse,
    OtorganteSoporte,
    PersonalTaller,
    SesionesResponse,
    TallerAltaResponse,
    TallerCreate,
    TallerDetalle,
    TallerRenombrar,
    TallerResumen,
)
from app.schemas.usuario import MessageResponse

logger = logging.getLogger(__name__)

_LONGITUD_PASSWORD = 12


def _password_temporal() -> str:
    """12 caracteres con al menos una letra y un número (contrato P1)."""
    caracteres = [
        secrets.choice(string.ascii_letters),
        secrets.choice(string.digits),
        *(
            secrets.choice(string.ascii_letters + string.digits)
            for _ in range(_LONGITUD_PASSWORD - 2)
        ),
    ]
    secrets.SystemRandom().shuffle(caracteres)
    return "".join(caracteres)


def _a_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _es_vigente(acceso: AccesoSoporte, ahora: datetime) -> bool:
    return _a_utc(acceso.desde) <= ahora < _a_utc(acceso.hasta) and acceso.revocado_en is None


def _acceso_response(db: Session, acceso: AccesoSoporte, ahora: datetime) -> AccesoSoporteResponse:
    otorgante = db.get(Usuario, acceso.otorgado_por_id) if acceso.otorgado_por_id else None
    return AccesoSoporteResponse(
        id=acceso.id,
        taller_id=acceso.taller_id,
        otorgado_por=(
            OtorganteSoporte(
                nombre=f"{otorgante.nombre} {otorgante.apellido}".strip(),
                email=otorgante.email,
            )
            if otorgante
            else None
        ),
        motivo=acceso.motivo,
        desde=acceso.desde,
        hasta=acceso.hasta,
        revocado_en=acceso.revocado_en,
        vigente=_es_vigente(acceso, ahora),
    )


def _resumen(db: Session, taller: Taller, conteos: dict[int, dict]) -> TallerResumen:
    c = conteos.get(taller.id, {})
    plan = db.get(Plan, taller.plan_codigo)
    return TallerResumen(
        id=taller.id,
        nombre=taller.nombre,
        estado=taller.estado,
        creado_en=taller.creado_en,
        suspendido_en=taller.suspendido_en,
        personal=c.get("personal", 0),
        clientes=c.get("clientes", 0),
        ordenes_mes=c.get("ordenes_mes", 0),
        ultimo_uso=c.get("ultimo_uso"),
        soporte_vigente_hasta=c.get("soporte_vigente_hasta"),
        terminos_aceptados_en=taller.terminos_aceptados_en,
        plan_codigo=taller.plan_codigo,
        suscripcion_estado=estado_del_taller(taller),
        suscripcion_vence_en=taller.suscripcion_vence_en,
        tipo_acceso=taller.tipo_acceso,
        max_personal=plan.max_personal if plan is not None else None,
    )


def _taller_o_404(db: Session, taller_id: int) -> Taller:
    taller = repository.get_taller(db, taller_id)
    if taller is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Taller no encontrado")
    return taller


def listar_talleres(
    db: Session,
    *,
    estado: str | None,
    q: str | None,
    pagina: ParametrosPagina | None,
) -> tuple[list[TallerResumen], int]:
    talleres, total = repository.listar_talleres(db, estado=estado, q=q, pagina=pagina)
    conteos = repository.conteos_por_taller(db)
    return [_resumen(db, t, conteos) for t in talleres], total


def detalle(db: Session, taller_id: int) -> TallerDetalle:
    taller = _taller_o_404(db, taller_id)
    conteos = repository.conteos_por_taller(db)
    base = _resumen(db, taller, conteos)

    personal = repository.personal_de_taller(db, taller.id)
    ingresos = repository.ultimos_ingresos(db, [u.email for u in personal])
    lista = [
        PersonalTaller(
            id=u.id,
            nombre=u.nombre,
            apellido=u.apellido,
            email=u.email,
            rol=u.rol,
            activo=u.activo,
            ultimo_ingreso=ingresos.get(u.email),
        )
        for u in personal
    ]

    ahora = datetime.now(timezone.utc)
    accesos = [
        _acceso_response(db, a, ahora)
        for a in repository.accesos_recientes(db, taller.id)
    ]

    return TallerDetalle(
        **base.model_dump(exclude={"personal"}),
        personal=lista,
        accesos_soporte=accesos,
    )


def _mandar_temporal(email: str, nombre: str, temporal: str, *, taller_nuevo: str | None = None) -> None:
    """La temporal va solo por correo. Si no sale, 502 y no se cambia nada.

    Excepción de desarrollo: sin correo configurado y fuera de producción la
    temporal queda en el log del servidor, para poder probar altas y resets en
    local. En producción un correo sin configurar es un 502 como cualquier otro."""
    envio = anyio.from_thread.run(
        partial(enviar_password_temporal, email, nombre, temporal, taller_nuevo=taller_nuevo)
    )
    if envio.resultado == "omitido" and not get_settings().es_produccion:
        logger.warning("Correo sin configurar (dev): contraseña temporal de %s: %s", email, temporal)
        return
    if envio.resultado != "enviado":
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "No se pudo enviar el correo con la contraseña temporal; no se hizo ningún cambio. "
                "Revisá la configuración de email."
            ),
        )


def crear_taller(db: Session, data: TallerCreate, usuario: Usuario) -> TallerAltaResponse:
    """Alta completa: taller con su tipo de acceso (demo por defecto,
    docs/Oferta.md) + su configuracion_taller + primer administrador con
    contraseña temporal. Todo con taller_id explícito (contexto plataforma).

    La temporal va por correo al administrador (nunca en la respuesta, igual que
    en ``restablecer_password``) y la tiene que cambiar en el primer ingreso.
    El correo sale antes de crear nada: si falla, no queda un taller sin acceso."""
    if users_repository.email_existe(db, data.admin.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese email",
        )
    # Antes de crear nada: un plan inexistente o inactivo responde 404.
    resuelto = acceso_taller.resolver(db, data.acceso)

    temporal = _password_temporal()
    _mandar_temporal(
        data.admin.email.lower().strip(),
        f"{data.admin.nombre.strip()} {data.admin.apellido.strip()}",
        temporal,
        taller_nuevo=data.nombre.strip(),
    )
    taller = repository.crear_taller(
        db,
        nombre=data.nombre.strip(),
        tipo_acceso=resuelto.tipo,
        plan_codigo=resuelto.plan.codigo,
        vence_en=resuelto.vence_en,
    )
    # La guardia de taller_id (app.db.session) no deja crear datos de un taller
    # desde la plataforma: se fija el taller recién creado un instante y se
    # vuelve a contexto plataforma apenas commitea.
    fijar_taller(db, taller.id)
    try:
        db.add(ConfiguracionTaller(taller_id=taller.id, nombre=taller.nombre))
        admin = Usuario(
            nombre=data.admin.nombre.strip(),
            apellido=data.admin.apellido.strip(),
            email=data.admin.email.lower().strip(),
            password_hash=hash_password(temporal),
            rol=RolUsuario.administrador,
            taller_id=taller.id,
            activo=True,
            debe_cambiar_password=True,
        )
        db.add(admin)
        acceso_taller.registrar_motivo(
            db, taller, resuelto, data.acceso.motivo, usuario, ruta="/api/v1/plataforma/talleres"
        )
        db.commit()
    finally:
        fijar_taller(db, None)
    db.refresh(taller)

    resumen = _resumen(db, taller, repository.conteos_por_taller(db))
    return TallerAltaResponse(taller=resumen, admin_email=admin.email)


def renombrar(db: Session, taller_id: int, data: TallerRenombrar) -> TallerResumen:
    taller = _taller_o_404(db, taller_id)
    taller = repository.actualizar_taller(db, taller, nombre=data.nombre.strip())
    return _resumen(db, taller, repository.conteos_por_taller(db))


def suspender(db: Session, taller_id: int) -> TallerResumen:
    taller = _taller_o_404(db, taller_id)
    taller = repository.cambiar_estado(db, taller, "suspendido")
    return _resumen(db, taller, repository.conteos_por_taller(db))


def reactivar(db: Session, taller_id: int) -> TallerResumen:
    taller = _taller_o_404(db, taller_id)
    taller = repository.cambiar_estado(db, taller, "activo")
    return _resumen(db, taller, repository.conteos_por_taller(db))


def restablecer_password(db: Session, user_id: int) -> MessageResponse:
    """Nueva contraseña temporal y token_version +1: cierra las sesiones.

    La temporal viaja SOLO por correo al dueño de la cuenta: si volviera en la
    respuesta, el superadmin podría entrar como el administrador del taller sin
    su consentimiento ni acceso de soporte (docs/Plataforma.md). Primero se
    manda el correo: si no sale, la contraseña no cambia y nadie queda afuera."""
    user = repository.get_personal(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    temporal = _password_temporal()
    _mandar_temporal(user.email, f"{user.nombre} {user.apellido}", temporal)
    users_repository.update(
        db,
        user,
        {
            "password_hash": hash_password(temporal),
            "token_version": user.token_version + 1,
            "debe_cambiar_password": True,
        },
    )
    return MessageResponse(detail=f"Enviamos una contraseña temporal a {user.email}")


def cerrar_sesiones(db: Session, user_id: int) -> SesionesResponse:
    """Solo sube token_version: los JWT emitidos antes quedan inválidos."""
    user = repository.get_personal(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    users_repository.update(db, user, {"token_version": user.token_version + 1})
    return SesionesResponse(detail=f"Se cerraron las sesiones de {user.email}")
