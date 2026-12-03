"""Motivo de un pago a devolver ('duplicado'): Mercado Pago lo cobró pero la
orden no pudo acreditarlo.

El código queda al principio del detalle de la fila de auditoría que escribe
``service._marcar_duplicado`` (``[motivo=<código>] ...``). Las filas anteriores
a este formato se deducen del estado de la orden.

``cargar_motivos`` resuelve el motivo de una lista de pagos con una sola query y
lo deja en ``pago.motivo_devolucion``, que es el atributo que lee
``PagoResponse``: todo service que devuelva pagos a la API lo llama antes de
serializar. Sin cargar, el schema responde ``None`` (no consulta nada).
"""
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auditoria import Auditoria

ORDEN_PAGADA = "orden_pagada"
COBRO_ANULADO = "cobro_anulado"
MONTO_DISTINTO = "monto_distinto"
MOTIVOS = (ORDEN_PAGADA, COBRO_ANULADO, MONTO_DISTINTO)

_PREFIJO = "[motivo="


def detalle_con_motivo(codigo: str, texto: str) -> str:
    """Detalle de auditoría con el código estable adelante."""
    return f"{_PREFIJO}{codigo}] {texto}"


def motivo_de_detalle(detalle: str | None) -> str | None:
    """El código del detalle, o None si no tiene el formato."""
    if not detalle or not detalle.startswith(_PREFIJO):
        return None
    codigo = detalle[len(_PREFIJO):].split("]", 1)[0]
    return codigo if codigo in MOTIVOS else None


def _motivo_por_estado(pago) -> str | None:
    """Filas viejas sin código: se deduce de cómo está la orden hoy."""
    orden = pago.orden
    if orden is None:
        return None
    if any(p.estado == "aprobado" for p in orden.pagos if p.id != pago.id):
        return ORDEN_PAGADA
    if orden.costo_final is None:
        return COBRO_ANULADO
    if pago.monto != orden.costo_final:
        return MONTO_DISTINTO
    return None


def cargar_motivos(db: Session, pagos: Iterable) -> None:
    """Deja ``motivo_devolucion`` en cada pago 'duplicado' (los demás, None).

    Una query para todos: el código del detalle de auditoría más reciente de
    cada pago o, sin ese registro, el que se deduce del estado de la orden."""
    pagos = list(pagos)
    duplicados = [p for p in pagos if p.estado == "duplicado"]
    for pago in pagos:
        pago.motivo_devolucion = None
    if not duplicados:
        return
    detalles = db.execute(
        select(Auditoria.entidad_id, Auditoria.detalle)
        .where(
            Auditoria.entidad == "pago",
            Auditoria.entidad_id.in_([p.id for p in duplicados]),
            Auditoria.detalle.startswith(_PREFIJO),
        )
        .order_by(Auditoria.id)
    )
    # Orden ascendente: la fila más reciente pisa a las anteriores.
    por_pago = {entidad_id: detalle for entidad_id, detalle in detalles}
    for pago in duplicados:
        pago.motivo_devolucion = (
            motivo_de_detalle(por_pago.get(pago.id)) or _motivo_por_estado(pago)
        )
