"""Suscripción del taller de la sesión y lógica compartida con la plataforma.

``PagoSuscripcion`` tiene ``taller_id`` pero no usa ``TallerMixin``: el filtro
automático de app.db.session no lo cubre, así que TODA consulta filtra por el
taller explícitamente (docs/Suscripciones.md, S1).

Es el único lugar que escribe ``PagoSuscripcion`` (``registrar_pago``): lo usan
el pago manual del superadmin y los cobros de Mercado Pago (suscripcion_mp).
"""
from collections.abc import Callable
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errores import PLAN_PERSONAL_EXCEDIDO, ErrorConCodigo
from app.core.funciones import FUNCIONES, taller_tiene
from app.core.suscripcion import (
    dias_para_vencer,
    estado_suscripcion,
    fechas_limite,
    hoy,
    periodo_siguiente,
    reservar_cupo,
)
from app.db.session import CLAVE_TALLER, SIN_FILTRO_TALLER, fijar_taller
from app.models import AdicionalTaller, PagoSuscripcion, Plan, Taller, Usuario
from app.models.suscripcion import EstadoPagoSuscripcion, MedioPagoSuscripcion
from app.models.usuario import ROLES_PERSONAL
from app.schemas.sin_dinero import ve_dinero
from app.schemas.suscripcion import (
    AdicionalResponse,
    PagoManualCreate,
    PagoSuscripcionResponse,
    PlanResponse,
    PlanUpdate,
    SuscripcionDetalleResponse,
    SuscripcionResponse,
)

_MSG_SIN_PERMISO = "No tenés permisos para esta acción"
# Un pago aprobado deja al taller en este tipo de acceso (docs/Oferta.md).
ACCESO_PAGO = "pago"
# Un pago en estos estados ya no cambia: un aviso repetido o contradictorio de
# Mercado Pago no deshace lo registrado.
_ESTADOS_FINALES = (EstadoPagoSuscripcion.aprobado, EstadoPagoSuscripcion.rechazado)

OyenteCambioPlan = Callable[[Taller, Plan], None]
# Quienes reaccionan a un cambio de plan ya guardado (hoy, el cobro automático
# de suscripcion_mp, que se anota al importarse). Así este módulo no importa a
# suscripcion_mp, que sí depende de este.
_oyentes_cambio_plan: list[OyenteCambioPlan] = []


def al_cambiar_plan(oyente: OyenteCambioPlan) -> OyenteCambioPlan:
    """Anota un oyente del cambio de plan (una sola vez aunque se repita)."""
    if oyente not in _oyentes_cambio_plan:
        _oyentes_cambio_plan.append(oyente)
    return oyente


def avisar_cambio_plan(taller: Taller, plan: Plan) -> None:
    """Avisa el plan nuevo a los oyentes. Ninguno rompe el cambio ya guardado."""
    for oyente in _oyentes_cambio_plan:
        oyente(taller, plan)


def taller_de_sesion(db: Session) -> Taller:
    """El taller de la sesión actual. Sin taller (plataforma/sistema) no hay
    suscripción que mostrar: el superadmin opera por /plataforma."""
    taller_id = db.info.get(CLAVE_TALLER)
    if taller_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_MSG_SIN_PERMISO)
    taller = db.get(Taller, taller_id)
    if taller is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Taller no encontrado")
    return taller


def taller_por_id(db: Session, taller_id: int) -> Taller:
    taller = db.get(Taller, taller_id)
    if taller is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Taller no encontrado")
    return taller


def personal_activo(db: Session, taller_id: int) -> int:
    """Personal activo del taller (admin, recepción, mecánico; nunca clientes)."""
    return (
        db.scalar(
            select(func.count(Usuario.id)).where(
                Usuario.taller_id == taller_id,
                Usuario.rol.in_(ROLES_PERSONAL),
                Usuario.activo.is_(True),
            )
        )
        or 0
    )


def plan_o_404(db: Session, codigo: str, *, solo_activos: bool) -> Plan:
    plan = db.get(Plan, codigo)
    if plan is None or (solo_activos and not plan.activo):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan no encontrado")
    return plan


def plan_del_taller(db: Session, taller: Taller) -> Plan:
    """Plan actual del taller, aunque esté inactivo (404 si no existe)."""
    return plan_o_404(db, taller.plan_codigo, solo_activos=False)


def plan_proximo(db: Session, taller: Taller) -> Plan | None:
    """Plan que eligió el taller para el próximo período, si hay uno pendiente."""
    if taller.plan_proximo_codigo is None:
        return None
    return plan_o_404(db, taller.plan_proximo_codigo, solo_activos=False)


def plan_a_cobrar(db: Session, taller: Taller) -> Plan:
    """El plan del próximo pago: el elegido para el próximo período o, sin
    cambio pendiente, el actual. Es el monto de la preapproval y el que tiene
    que coincidir con cada cobro de Mercado Pago."""
    return plan_proximo(db, taller) or plan_del_taller(db, taller)


def estado_del_taller(taller: Taller) -> str:
    """Estado de la suscripción según el vencimiento y el tipo de acceso."""
    return estado_suscripcion(taller.suscripcion_vence_en, tipo_acceso=taller.tipo_acceso)


def adicionales_vigentes(db: Session, taller_id: int) -> list[AdicionalTaller]:
    """Adicionales activos del taller dentro de su vigencia (null = sin límite)."""
    dia = hoy()
    stmt = (
        select(AdicionalTaller)
        .where(
            AdicionalTaller.taller_id == taller_id,
            AdicionalTaller.activo.is_(True),
            (AdicionalTaller.desde.is_(None)) | (AdicionalTaller.desde <= dia),
            (AdicionalTaller.hasta.is_(None)) | (AdicionalTaller.hasta >= dia),
        )
        .order_by(AdicionalTaller.codigo)
    )
    return list(db.scalars(stmt))


def funciones_efectivas(db: Session, taller: Taller) -> list[str]:
    """Funciones del plan más las de los adicionales vigentes, en el orden de
    app/core/funciones.py."""
    return [f for f in FUNCIONES if taller_tiene(db, taller, f)]


def armar_suscripcion(db: Session, taller: Taller) -> SuscripcionResponse:
    """SuscripcionResponse del taller: la usa el taller y también la plataforma."""
    plan = plan_del_taller(db, taller)
    proximo = plan_proximo(db, taller)
    vence_en = taller.suscripcion_vence_en
    fin_gracia, fin_acceso = fechas_limite(vence_en, tipo_acceso=taller.tipo_acceso)
    return SuscripcionResponse(
        plan=PlanResponse.model_validate(plan),
        plan_proximo=PlanResponse.model_validate(proximo) if proximo else None,
        vence_en=vence_en,
        estado=estado_del_taller(taller),
        dias_para_vencer=dias_para_vencer(vence_en),
        cobro_automatico=taller.cobro_automatico,
        personal_activo=personal_activo(db, taller.id),
        max_personal=plan.max_personal,
        proximo_monto=(proximo or plan).precio_mensual,
        tipo_acceso=taller.tipo_acceso,
        adicionales=[
            AdicionalResponse.model_validate(a) for a in adicionales_vigentes(db, taller.id)
        ],
        funciones_efectivas=funciones_efectivas(db, taller),
        fin_gracia=fin_gracia,
        fin_acceso=fin_acceso,
    )


# --- Lado del taller ---------------------------------------------------------


def obtener(db: Session, usuario: Usuario | None = None) -> SuscripcionResponse:
    """Suscripción del taller de la sesión; sin precios si el rol no ve dinero."""
    respuesta = armar_suscripcion(db, taller_de_sesion(db))
    respuesta.sin_dinero = usuario is not None and not ve_dinero(usuario)
    return respuesta


def planes(db: Session, usuario: Usuario | None = None) -> list[PlanResponse]:
    """Planes activos para que el taller elija el suyo; sin precios si el rol
    no ve dinero."""
    sin_dinero = usuario is not None and not ve_dinero(usuario)
    stmt = select(Plan).where(Plan.activo.is_(True)).order_by(Plan.codigo)
    respuesta = [PlanResponse.model_validate(p) for p in db.scalars(stmt)]
    for plan in respuesta:
        plan.sin_dinero = sin_dinero
    return respuesta


def exigir_cupo_plan(db: Session, taller: Taller, plan: Plan) -> None:
    """Bajar a un plan con menos lugar que el personal activo: 409 del contrato.

    Reserva el cupo del taller hasta el commit del cambio (el mismo lock que el
    alta de personal): si no, un alta simultánea cuenta con el plan viejo y el
    taller queda por encima del límite del plan nuevo."""
    reservar_cupo(db, taller.id)
    if plan.max_personal is not None and personal_activo(db, taller.id) > plan.max_personal:
        raise ErrorConCodigo(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tu personal activo supera el límite de ese plan",
            codigo=PLAN_PERSONAL_EXCEDIDO,
        )


def elegir_plan(db: Session, taller: Taller, codigo: str) -> SuscripcionResponse:
    """El taller elige su plan: rige desde el próximo período, con el próximo
    pago aprobado (``aplicar_pago_aprobado``). Hasta entonces sigue el plan
    vigente, así una demo o un piloto no suben gratis y un taller pago no usa
    un plan más caro que el que pagó (ni baja justo antes del cobro).

    Elegir el plan vigente cancela el cambio pendiente. El cupo de personal se
    valida contra el plan elegido: con más personal que su límite, 409 (el
    administrador puede dar de baja personal aunque el taller esté en solo
    lectura o suspendido, ver core/dependencies.py). Solo planes activos."""
    plan = plan_o_404(db, codigo, solo_activos=True)
    if plan.codigo == taller.plan_codigo:
        taller.plan_proximo_codigo = None
    else:
        exigir_cupo_plan(db, taller, plan)
        taller.plan_proximo_codigo = plan.codigo
    db.add(taller)
    db.commit()
    db.refresh(taller)
    avisar_cambio_plan(taller, plan)
    return armar_suscripcion(db, taller)


def cambiar_plan(db: Session, taller: Taller, codigo: str) -> SuscripcionResponse:
    """Cambio de plan de la plataforma (superadmin): rige ya y descarta el
    cambio que el taller tuviera pendiente. Solo planes activos: uno inactivo
    o inexistente responde 404."""
    plan = plan_o_404(db, codigo, solo_activos=True)
    exigir_cupo_plan(db, taller, plan)
    taller.plan_codigo = plan.codigo
    taller.plan_proximo_codigo = None
    db.add(taller)
    db.commit()
    db.refresh(taller)
    avisar_cambio_plan(taller, plan)
    return armar_suscripcion(db, taller)


def _nombres_de_registro(db: Session, pagos: list[PagoSuscripcion]) -> dict[int, str]:
    """Nombre de quien registró cada pago. Sin filtro de taller: los pagos
    manuales los registra el superadmin, que no pertenece al taller."""
    ids = {p.registrado_por_id for p in pagos if p.registrado_por_id}
    if not ids:
        return {}
    stmt = select(Usuario).where(Usuario.id.in_(ids)).execution_options(
        **{SIN_FILTRO_TALLER: True}
    )
    return {u.id: f"{u.nombre} {u.apellido}".strip() for u in db.scalars(stmt)}


def _a_response(pago: PagoSuscripcion, nombres: dict[int, str]) -> PagoSuscripcionResponse:
    return PagoSuscripcionResponse(
        id=pago.id,
        monto=pago.monto,
        periodo_desde=pago.periodo_desde,
        periodo_hasta=pago.periodo_hasta,
        medio=pago.medio,
        estado=pago.estado,
        referencia=pago.referencia,
        registrado_por=nombres.get(pago.registrado_por_id),
        creado_en=pago.creado_en,
    )


def pagos_del_taller(
    db: Session, taller_id: int, usuario: Usuario | None = None
) -> list[PagoSuscripcionResponse]:
    """Pagos de la suscripción del taller, más nuevo primero; sin montos si el
    rol no ve dinero."""
    sin_dinero = usuario is not None and not ve_dinero(usuario)
    stmt = (
        select(PagoSuscripcion)
        .where(PagoSuscripcion.taller_id == taller_id)
        .order_by(PagoSuscripcion.id.desc())
    )
    pagos = list(db.scalars(stmt))
    nombres = _nombres_de_registro(db, pagos)
    respuesta = [_a_response(p, nombres) for p in pagos]
    for pago in respuesta:
        pago.sin_dinero = sin_dinero
    return respuesta


# --- Lado de la plataforma ----------------------------------------------------


def listar_planes(db: Session) -> list[PlanResponse]:
    """Todos los planes, activos e inactivos (superadmin)."""
    stmt = select(Plan).order_by(Plan.codigo)
    return [PlanResponse.model_validate(p) for p in db.scalars(stmt)]


def actualizar_plan(db: Session, codigo: str, datos: PlanUpdate) -> PlanResponse:
    plan = plan_o_404(db, codigo, solo_activos=False)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(plan, campo, valor)
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return PlanResponse.model_validate(plan)


def suscripcion_con_pagos(db: Session, taller_id: int) -> SuscripcionDetalleResponse:
    taller = taller_por_id(db, taller_id)
    base = armar_suscripcion(db, taller)
    return SuscripcionDetalleResponse(
        **base.model_dump(), pagos=pagos_del_taller(db, taller.id)
    )


def _pago_por_mp_id(db: Session, taller_id: int, mp_payment_id: str) -> PagoSuscripcion | None:
    return db.scalar(
        select(PagoSuscripcion).where(
            PagoSuscripcion.mp_payment_id == mp_payment_id,
            PagoSuscripcion.taller_id == taller_id,
        )
    )


def _actualizar_estado(
    db: Session, taller: Taller, pago: PagoSuscripcion, estado: str, meses: int
) -> PagoSuscripcion | None:
    """El mismo cobro avisado otra vez (p. ej. pendiente y después aprobado).
    Al aprobarse recalcula el período y extiende el vencimiento. None si el
    pago ya estaba en un estado final."""
    if pago.estado in _ESTADOS_FINALES:
        return None
    pago.estado = estado
    if estado == EstadoPagoSuscripcion.aprobado:
        pago.periodo_desde, pago.periodo_hasta = periodo_siguiente(
            taller.suscripcion_vence_en, meses
        )
        aplicar_pago_aprobado(db, taller, pago.periodo_hasta, pago.monto)
    return pago


def _taller_bloqueado(db: Session, taller_id: int) -> Taller | None:
    """La fila del taller con lock (FOR UPDATE; se ignora en SQLite) y datos
    frescos: la extensión del vencimiento se calcula siempre sobre el valor
    confirmado, nunca sobre una copia leída antes de la carrera.

    ``db.flush()`` antes de releer: con ``autoflush`` apagado,
    ``populate_existing`` pisaría los cambios pendientes de la misma fila."""
    db.flush()
    return db.scalar(
        select(Taller)
        .where(Taller.id == taller_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def registrar_pago(
    db: Session,
    taller: Taller,
    *,
    monto: Decimal,
    medio: MedioPagoSuscripcion,
    estado: EstadoPagoSuscripcion,
    meses: int = 1,
    fecha: date | None = None,
    referencia: str | None = None,
    registrado_por_id: int | None = None,
    mp_payment_id: str | None = None,
) -> PagoSuscripcion | None:
    """Registra un pago de la suscripción (sin commitear). Si queda aprobado,
    extiende el vencimiento y pasa el taller a pago.

    Período: ``periodo_siguiente(vencimiento, meses, fecha)``. Con
    ``mp_payment_id`` es idempotente: si el cobro ya existe se actualiza su
    estado (``_actualizar_estado``). La fila del taller queda bloqueada
    (``_taller_bloqueado``) para que dos pagos simultáneos no calculen el
    período sobre el mismo vencimiento. Si el INSERT choca con el UNIQUE de
    ``mp_payment_id`` (otro request ganó la carrera), se relee la fila y se le
    aplica la transición: el aviso aprobado no se pierde."""
    taller_id = taller.id
    taller = _taller_bloqueado(db, taller_id) or taller
    if mp_payment_id is not None:
        existente = _pago_por_mp_id(db, taller_id, mp_payment_id)
        if existente is not None:
            return _actualizar_estado(db, taller, existente, estado, meses)
    desde, hasta = periodo_siguiente(taller.suscripcion_vence_en, meses, fecha)
    pago = PagoSuscripcion(
        taller_id=taller_id,
        monto=monto,
        periodo_desde=desde,
        periodo_hasta=hasta,
        medio=medio,
        estado=estado,
        referencia=referencia,
        mp_payment_id=mp_payment_id,
        registrado_por_id=registrado_por_id,
    )
    db.add(pago)
    taller_de_la_sesion = db.info.get(CLAVE_TALLER)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        fijar_taller(db, taller_de_la_sesion)
        if mp_payment_id is None:
            return None
        # Otro request registró el mismo cobro en el medio: la fila existe y
        # hay que aplicarle la transición (un pendiente -> aprobado no se
        # pierde). Se relee el taller con lock porque su vencimiento pudo
        # cambiar con ese otro pago.
        existente = _pago_por_mp_id(db, taller_id, mp_payment_id)
        if existente is None:
            return None
        return _actualizar_estado(
            db, _taller_bloqueado(db, taller_id) or taller, existente, estado, meses
        )
    if estado == EstadoPagoSuscripcion.aprobado:
        aplicar_pago_aprobado(db, taller, hasta, monto)
    return pago


def registrar_pago_manual(
    db: Session, taller: Taller, datos: PagoManualCreate, usuario: Usuario
) -> PagoSuscripcion:
    """Pago manual aprobado del superadmin: el período arranca en
    max(vencimiento + 1, fecha del pago o hoy) y dura ``meses``."""
    pago = registrar_pago(
        db,
        taller,
        monto=datos.monto,
        medio=MedioPagoSuscripcion.manual,
        estado=EstadoPagoSuscripcion.aprobado,
        meses=datos.meses,
        fecha=datos.fecha,
        referencia=datos.referencia,
        registrado_por_id=usuario.id,
    )
    if pago is None:
        # registrar_pago ya hizo rollback (IntegrityError): no hay pago que
        # devolver, y sin esto el refresh sobre None era un 500.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se pudo registrar el pago; revisá si ya estaba cargado y probá de nuevo",
        )
    db.commit()
    db.refresh(pago)
    return pago


def aplicar_pago_aprobado(
    db: Session, taller: Taller, pagado_hasta: date, monto: Decimal
) -> None:
    """Un pago aprobado extiende el vencimiento y, si el taller era demo o
    piloto, lo pasa a pago (docs/Oferta.md).

    El plan elegido para el próximo período solo se aplica si el monto pagado
    es el de ese plan (misma regla que los cobros de Mercado Pago, ver
    ``plan_a_cobrar``). Un pago manual cargado al precio del plan vigente
    extiende igual, pero no compra el plan nuevo: el cambio queda pendiente
    para el pago que sí lo cubra."""
    taller.suscripcion_vence_en = pagado_hasta
    taller.tipo_acceso = ACCESO_PAGO
    proximo = plan_proximo(db, taller)
    if proximo is not None and monto == proximo.precio_mensual:
        taller.plan_codigo = proximo.codigo
        taller.plan_proximo_codigo = None


def pago_response(db: Session, pago: PagoSuscripcion) -> PagoSuscripcionResponse:
    return _a_response(pago, _nombres_de_registro(db, [pago]))


def ajustar_vencimiento(db: Session, taller: Taller, vence_en: date) -> SuscripcionResponse:
    """Corrección o cortesía: cambia el vencimiento a mano. El POST ya queda
    auditado por el middleware de auditoría."""
    taller.suscripcion_vence_en = vence_en
    db.add(taller)
    db.commit()
    db.refresh(taller)
    return armar_suscripcion(db, taller)
