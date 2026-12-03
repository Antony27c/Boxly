from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, model_validator

from app.api.v1.pagos.motivos import motivo_devolucion
from app.models.pago import Pago


class PagoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    orden_id: int
    monto: Decimal
    estado: str
    medio: str = "mercadopago"
    referencia: Optional[str] = None
    preference_id: Optional[str] = None
    payment_id: Optional[str] = None
    creado_en: datetime
    fecha_pago: Optional[datetime] = None
    # Solo en un pago 'duplicado' (a devolver): por qué no se acreditó.
    motivo_devolucion: Optional[
        Literal["orden_pagada", "cobro_anulado", "monto_distinto"]
    ] = None

    @model_validator(mode="wrap")
    @classmethod
    def _con_motivo(cls, data, handler):
        respuesta = handler(data)
        if isinstance(data, Pago) and respuesta.motivo_devolucion is None:
            respuesta.motivo_devolucion = motivo_devolucion(data)
        return respuesta


class PreferenciaPagoResponse(BaseModel):
    pago_id: int
    orden_id: int
    monto: Decimal
    estado: str
    preference_id: Optional[str] = None
    url_pago: str


class ConfirmarPagoRequest(BaseModel):
    payment_id: str


class SimularPagoRequest(BaseModel):
    estado: Literal["aprobado", "rechazado"]
