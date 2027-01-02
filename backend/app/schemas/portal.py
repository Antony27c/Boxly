from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

from app.schemas.detalle_orden import DetalleOrdenResponse
from app.schemas.imagen_orden import ImagenOrdenResponse
from app.schemas.orden import HistorialResponse
from app.schemas.pago import PagoResponse
from app.schemas.presupuesto import PresupuestoResponse
from app.schemas.vehiculo import VehiculoResponse


class OrdenActivaResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    estado: str
    fecha_ingreso: datetime


class MiVehiculoResponse(VehiculoResponse):
    orden_activa: Optional[OrdenActivaResumen] = None
    ordenes_total: int = 0


class MiOrdenResumen(BaseModel):
    id: int
    codigo: str
    estado: str
    vehiculo_id: int
    vehiculo_patente: str
    vehiculo_marca: str
    vehiculo_modelo: str
    fecha_ingreso: datetime
    fecha_estimada_entrega: Optional[datetime] = None
    costo_final: Optional[Decimal] = None
    pagada: bool = False


class VehiculoResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patente: str
    marca: str
    modelo: str
    anio: Optional[int] = None


class EtapaResponse(BaseModel):
    codigo: str
    nombre: str
    descripcion: str


class PasoResponse(BaseModel):
    codigo: str
    nombre: str
    estado: Literal["completado", "actual", "pendiente", "omitido"]


class MiOrdenDetalle(BaseModel):
    id: int
    codigo: str
    estado: str
    descripcion_ingreso: str
    diagnostico: Optional[str] = None
    mecanico_nombre: Optional[str] = None
    costo_estimado: Optional[Decimal] = None
    costo_final: Optional[Decimal] = None
    fecha_ingreso: datetime
    fecha_estimada_entrega: Optional[datetime] = None
    fecha_entrega: Optional[datetime] = None
    vehiculo: VehiculoResumen
    etapa_actual: EtapaResponse
    pasos: list[PasoResponse]
    historial: list[HistorialResponse]
    imagenes: list[ImagenOrdenResponse] = []
    detalles: list[DetalleOrdenResponse]
    lineas_a_cotizar: int = 0
    # True cuando hay líneas sin cotizar: `total` solo suma lo ya cotizado.
    total_parcial: bool = False
    total: Optional[Decimal] = None
    pagada: bool = False
    puede_pagar: bool = False
    pago: Optional[PagoResponse] = None
    presupuestos: list[PresupuestoResponse] = []
