from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.sin_dinero import SinDineroMixin


class DetalleOrdenCreate(BaseModel):
    repuesto_id: Optional[int] = Field(default=None, gt=0)
    descripcion: Optional[str] = Field(default=None, max_length=200)
    cantidad: int = Field(default=1, ge=1)
    precio_unitario: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )

    @field_validator("descripcion", mode="before")
    @classmethod
    def normalizar_descripcion(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class DetallePrecioUpdate(BaseModel):
    """Precio de una línea: cotizar o corregir (solo administración y recepción)."""

    precio_unitario: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class DetalleOrdenResponse(SinDineroMixin, BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # Precio unitario y subtotal son dinero: el mecánico recibe null (el
    # servidor igual los guarda; `a_cotizar` sigue marcando la cotización).
    _CAMPOS_DINERO = {"precio_unitario": None, "subtotal": None}

    id: int
    orden_id: int
    repuesto_id: Optional[int] = None
    repuesto_nombre: Optional[str] = None
    descripcion: str
    cantidad: int
    precio_unitario: Optional[Decimal] = None
    a_cotizar: bool = False
    subtotal: Optional[Decimal] = None
    # None = todavía no está en un presupuesto que siga en pie.
    presupuesto: Optional[Literal["esperando", "aceptado"]] = None
