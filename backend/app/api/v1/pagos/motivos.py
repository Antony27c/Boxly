"""Motivo de un pago a devolver ('duplicado'): Mercado Pago lo cobró pero la
orden no pudo acreditarlo.

El código queda al principio del detalle de la fila de auditoría que escribe
``service._marcar_duplicado`` (``[motivo=<código>] ...``) y ``PagoResponse``
lo lee de ahí. Las filas anteriores a este formato se deducen del estado de la
orden (``motivo_devolucion``).
"""
from sqlalchemy import select
from sqlalchemy.orm import object_session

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


def motivo_devolucion(pago) -> str | None:
    """Motivo de un pago 'duplicado': el de su auditoría o, sin ella, el estado."""
    if pago.estado != "duplicado":
        return None
    db = object_session(pago)
    if db is not None:
        detalle = db.scalar(
            select(Auditoria.detalle)
            .where(
                Auditoria.entidad == "pago",
                Auditoria.entidad_id == pago.id,
                Auditoria.detalle.startswith(_PREFIJO),
            )
            .order_by(Auditoria.id.desc())
            .limit(1)
        )
        codigo = motivo_de_detalle(detalle)
        if codigo is not None:
            return codigo
    return _motivo_por_estado(pago)
