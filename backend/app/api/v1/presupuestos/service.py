"""Presupuesto de una orden: el taller lo envía y el cliente lo responde desde su portal.

Los trabajos salen de las líneas de la orden. Lo que el cliente no acepta se quita de la
orden (y el repuesto vuelve al stock), así no se le puede cobrar algo que no autorizó.
"""
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.ordenes.repository import orden_repository
from app.api.v1.ordenes.service import orden_service
from app.api.v1.presupuestos import repository
from app.api.v1.repuestos.service import registrar_movimiento_stock
from app.api.v1.telegram.service import programar_aviso_orden
from app.core.funciones import FUNCION_PRESUPUESTO_PARTES, taller_tiene
from app.models import ImagenOrden, Orden, Presupuesto, PresupuestoItem, Repuesto, Taller, Usuario
from app.schemas.imagen_orden import ImagenOrdenResponse
from app.schemas.presupuesto import (
    DecisionItem,
    PresupuestoItemResponse,
    PresupuestoPendiente,
    PresupuestoResponse,
)

MAX_PENDIENTES = 100


def _conflicto(detalle: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=detalle)


def _obtener(db: Session, orden_id: int, presupuesto_id: int) -> Presupuesto:
    presupuesto = db.scalar(
        select(Presupuesto).where(Presupuesto.id == presupuesto_id, Presupuesto.orden_id == orden_id)
    )
    if presupuesto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Presupuesto no encontrado")
    return presupuesto


def _anotar(db: Session, orden: Orden, usuario_id: int, comentario: str) -> None:
    orden_repository.guardar_historial(
        db, orden_id=orden.id, usuario_id=usuario_id, estado_anterior=orden.estado,
        estado_nuevo=orden.estado, comentario=comentario,
    )


def _total(items) -> Decimal:
    return sum((item.subtotal for item in items), Decimal("0"))


# --- Lectura ----------------------------------------------------------------------


def listar(db: Session, orden_id: int, *, sin_dinero: bool = False) -> list[PresupuestoResponse]:
    """Del más nuevo al más viejo. Quien llama ya validó que puede ver la orden."""
    fotos = {
        foto.id: ImagenOrdenResponse.model_validate(foto)
        for foto in db.scalars(select(ImagenOrden).where(ImagenOrden.orden_id == orden_id))
    }
    return [_respuesta(p, fotos, sin_dinero) for p in repository.listar(db, orden_id)]


def _respuesta(presupuesto: Presupuesto, fotos: dict, sin_dinero: bool) -> PresupuestoResponse:
    quien = presupuesto.respondido_por
    items = [
        PresupuestoItemResponse(
            id=item.id, descripcion=item.descripcion, cantidad=item.cantidad,
            precio_unitario=None if sin_dinero else item.precio_unitario,
            subtotal=None if sin_dinero else item.subtotal,
            aceptado=item.aceptado, fotos=[fotos[i] for i in item.fotos if i in fotos],
        )
        for item in presupuesto.items
    ]
    return PresupuestoResponse(
        id=presupuesto.id, orden_id=presupuesto.orden_id, numero=presupuesto.numero,
        estado=presupuesto.estado, por_partes=presupuesto.por_partes,
        enviado_en=presupuesto.enviado_en, consulta=presupuesto.consulta,
        consultado_en=presupuesto.consultado_en, respondido_en=presupuesto.respondido_en,
        respondido_por_nombre=f"{quien.nombre} {quien.apellido}" if quien else None,
        medio=presupuesto.medio, visto=presupuesto.visto_en is not None,
        total=None if sin_dinero else _total(presupuesto.items),
        total_aceptado=(
            None if sin_dinero or presupuesto.estado != "respondido"
            else _total(i for i in presupuesto.items if i.aceptado)
        ),
        items=items,
    )


def _una(db: Session, orden_id: int, presupuesto_id: int) -> PresupuestoResponse:
    return next(p for p in listar(db, orden_id) if p.id == presupuesto_id)


def _situacion(presupuesto: Presupuesto) -> str:
    if presupuesto.estado == "enviado":
        sin_mirar = presupuesto.consulta is not None and presupuesto.visto_en is None
        return "duda" if sin_mirar else "esperando"
    aceptados = [item.aceptado for item in presupuesto.items]
    if all(aceptados):
        return "aceptado"
    return "aceptado_en_parte" if any(aceptados) else "no_aceptado"


def pendientes(db: Session) -> list[PresupuestoPendiente]:
    filas = []
    for presupuesto in repository.sin_cerrar(db, MAX_PENDIENTES):
        orden = presupuesto.orden
        situacion = _situacion(presupuesto)
        desde = {"esperando": presupuesto.enviado_en, "duda": presupuesto.consultado_en}
        filas.append(
            PresupuestoPendiente(
                id=presupuesto.id, orden_id=orden.id, orden_codigo=orden.codigo,
                cliente=f"{orden.cliente.nombre} {orden.cliente.apellido}",
                vehiculo=f"{orden.vehiculo.marca} {orden.vehiculo.modelo}",
                situacion=situacion,
                # De lo aceptado en parte interesa lo que se va a cobrar.
                total=_total(
                    i for i in presupuesto.items
                    if i.aceptado or situacion != "aceptado_en_parte"
                ),
                desde=desde.get(situacion, presupuesto.respondido_en),
            )
        )
    return filas


# --- Taller -----------------------------------------------------------------------


def enviar(
    db: Session, orden_id: int, usuario: Usuario, tareas: BackgroundTasks
) -> PresupuestoResponse:
    """Manda los trabajos que el cliente todavía no aceptó."""
    orden = orden_service._orden_bloqueada(db, orden_id)
    orden_service._validar_orden_editable(orden)
    if repository.abierto(db, orden_id):
        raise _conflicto("Ya hay un presupuesto esperando respuesta. Anulalo para mandar otro.")
    aceptadas = repository.lineas_aceptadas(db, orden_id)
    nuevas = [d for d in orden.detalles if d.id not in aceptadas]
    if not nuevas:
        raise _conflicto("No hay trabajos nuevos para presupuestar.")
    if any(d.precio_unitario is None for d in nuevas):
        raise _conflicto("Hay trabajos sin precio. Cotizalos antes de mandar el presupuesto.")
    fotos: dict[int, list[int]] = {}
    for imagen in orden.imagenes:
        if imagen.detalle_id is not None:
            fotos.setdefault(imagen.detalle_id, []).append(imagen.id)
    anteriores = repository.listar(db, orden_id)
    presupuesto = Presupuesto(
        orden_id=orden.id, taller_id=orden.taller_id,
        numero=anteriores[0].numero + 1 if anteriores else 1,
        por_partes=taller_tiene(db, db.get(Taller, orden.taller_id), FUNCION_PRESUPUESTO_PARTES),
        enviado_por_id=usuario.id,
        items=[
            PresupuestoItem(
                detalle_id=d.id, descripcion=d.descripcion, cantidad=d.cantidad,
                precio_unitario=d.precio_unitario, fotos=fotos.get(d.id, []),
            )
            for d in nuevas
        ],
    )
    db.add(presupuesto)
    orden.costo_estimado = sum(d.cantidad * d.precio_unitario for d in orden.detalles)
    _anotar(db, orden, usuario.id, f"Presupuesto {presupuesto.numero} enviado al cliente")
    db.commit()
    # Telegram va antes: si la tarea del correo falla, corta las siguientes.
    programar_aviso_orden(tareas, orden_id, tipo="presupuesto")
    if orden.cliente.email:
        tareas.add_task(orden_service.enviar_y_registrar_aviso, orden_id, "", None, "presupuesto")
    return _una(db, orden_id, presupuesto.id)


def anular(db: Session, orden_id: int, presupuesto_id: int, usuario: Usuario) -> PresupuestoResponse:
    orden = orden_service._orden_bloqueada(db, orden_id)
    presupuesto = _obtener(db, orden_id, presupuesto_id)
    if presupuesto.estado != "enviado":
        raise _conflicto("Solo se anula un presupuesto que espera respuesta.")
    presupuesto.estado = "anulado"
    _anotar(db, orden, usuario.id, f"Presupuesto {presupuesto.numero} anulado")
    db.commit()
    return _una(db, orden_id, presupuesto_id)


def marcar_visto(db: Session, orden_id: int, presupuesto_id: int) -> PresupuestoResponse:
    presupuesto = _obtener(db, orden_id, presupuesto_id)
    if presupuesto.visto_en is None and (presupuesto.respondido_en or presupuesto.consultado_en):
        presupuesto.visto_en = datetime.now(timezone.utc)
        db.commit()
    return _una(db, orden_id, presupuesto_id)


# --- Respuesta --------------------------------------------------------------------


def _validar_decisiones(presupuesto: Presupuesto, decisiones: list[DecisionItem]) -> dict[int, bool]:
    elegido = {d.item_id: d.acepta for d in decisiones}
    if len(elegido) != len(decisiones) or set(elegido) != {item.id for item in presupuesto.items}:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Falta decidir sobre algún trabajo"
        )
    if not presupuesto.por_partes and len(set(elegido.values())) > 1:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Este presupuesto se acepta o se rechaza completo",
        )
    return elegido


def _quitar_linea(db: Session, orden: Orden, detalle_id: int) -> None:
    detalle = orden_repository.obtener_detalle(db, orden.id, detalle_id)
    if detalle is None:
        return
    repuesto_id, cantidad = detalle.repuesto_id, detalle.cantidad
    repository.soltar_linea(db, detalle_id)
    if orden_repository.borrar_detalle(db, detalle) and repuesto_id is not None:
        repuesto = db.get(Repuesto, repuesto_id)
        if repuesto is not None:
            registrar_movimiento_stock(db, repuesto, cantidad)


def responder(
    db: Session, orden_id: int, presupuesto_id: int, decisiones: list[DecisionItem],
    usuario: Usuario, medio: str,
) -> PresupuestoResponse:
    orden = orden_service._orden_bloqueada(db, orden_id)
    presupuesto = _obtener(db, orden_id, presupuesto_id)
    db.refresh(presupuesto)
    if presupuesto.estado == "anulado":
        raise _conflicto("El taller anuló este presupuesto.")
    if presupuesto.estado == "respondido":
        raise _conflicto("Este presupuesto ya fue respondido.")
    orden_service._validar_orden_editable(orden)
    elegido = _validar_decisiones(presupuesto, decisiones)

    ahora = datetime.now(timezone.utc)
    presupuesto.estado = "respondido"
    presupuesto.respondido_en = ahora
    presupuesto.respondido_por_id = usuario.id
    presupuesto.medio = medio
    # Si la cargó el mostrador ya la conoce; si contestó el cliente, hay que mostrársela.
    presupuesto.visto_en = None if medio == "portal" else ahora
    rechazadas = []
    for item in presupuesto.items:
        item.aceptado = elegido[item.id]
        if not item.aceptado and item.detalle_id is not None:
            rechazadas.append(item.detalle_id)
    db.flush()
    orden.costo_estimado = sum(
        (
            d.cantidad * d.precio_unitario
            for d in orden.detalles
            if d.id not in rechazadas and d.precio_unitario is not None
        ),
        Decimal("0"),
    )
    for detalle_id in rechazadas:
        _quitar_linea(db, orden, detalle_id)

    aceptados = sum(elegido.values())
    como = {"portal": "desde el portal", "telefono": "por teléfono", "local": "en el taller"}[medio]
    if aceptados == len(elegido):
        que = "aceptó el"
    elif aceptados:
        que = f"aceptó {aceptados} de {len(elegido)} trabajos del"
    else:
        que = "no aceptó el"
    _anotar(db, orden, usuario.id, f"El cliente {que} presupuesto {presupuesto.numero} {como}")
    db.commit()
    return _una(db, orden_id, presupuesto_id)


def consultar(
    db: Session, orden_id: int, presupuesto_id: int, texto: str
) -> PresupuestoResponse:
    """El cliente tiene una duda: el presupuesto sigue esperando su respuesta."""
    orden_service._orden_bloqueada(db, orden_id)
    presupuesto = _obtener(db, orden_id, presupuesto_id)
    db.refresh(presupuesto)
    if presupuesto.estado != "enviado":
        raise _conflicto("Este presupuesto ya no espera respuesta.")
    presupuesto.consulta = texto
    presupuesto.consultado_en = datetime.now(timezone.utc)
    presupuesto.visto_en = None
    db.commit()
    return _una(db, orden_id, presupuesto_id)
