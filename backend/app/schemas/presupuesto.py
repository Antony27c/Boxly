from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.imagen_orden import ImagenOrdenResponse


class DecisionItem(BaseModel):
    item_id: int
    acepta: bool


class RespuestaPresupuesto(BaseModel):
    """Una decisión por cada trabajo del presupuesto."""

    decisiones: list[DecisionItem] = Field(min_length=1, max_length=200)


class RespuestaEnTaller(RespuestaPresupuesto):
    medio: Literal["telefono", "local"]


class ConsultaPresupuesto(BaseModel):
    texto: str = Field(max_length=500)

    @field_validator("texto")
    @classmethod
    def _con_texto(cls, valor: str) -> str:
        valor = valor.strip()
        if len(valor) < 3:
            raise ValueError("Escribí tu duda")
        return valor


class PresupuestoItemResponse(BaseModel):
    id: int
    descripcion: str
    cantidad: int
    # None para el mecánico, que no ve dinero.
    precio_unitario: Optional[Decimal] = None
    subtotal: Optional[Decimal] = None
    aceptado: Optional[bool] = None
    fotos: list[ImagenOrdenResponse] = []


class PresupuestoResponse(BaseModel):
    id: int
    orden_id: int
    numero: int
    estado: Literal["enviado", "respondido", "anulado"]
    por_partes: bool
    enviado_en: datetime
    consulta: Optional[str] = None
    consultado_en: Optional[datetime] = None
    respondido_en: Optional[datetime] = None
    respondido_por_nombre: Optional[str] = None
    medio: Optional[str] = None
    visto: bool = False
    total: Optional[Decimal] = None
    total_aceptado: Optional[Decimal] = None
    items: list[PresupuestoItemResponse]


class PresupuestoPendiente(BaseModel):
    """Fila para la pantalla Hoy: lo que falta contestar o lo que nadie miró."""

    id: int
    orden_id: int
    orden_codigo: str
    cliente: str
    vehiculo: str
    situacion: Literal["esperando", "duda", "aceptado", "aceptado_en_parte", "no_aceptado"]
    total: Decimal
    desde: datetime
