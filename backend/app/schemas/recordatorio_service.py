from datetime import date, datetime, timedelta
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.suscripcion import hoy

MAXIMO = timedelta(days=5 * 366)


class RecordatorioServiceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    trabajo: str = Field(min_length=2, max_length=120)
    fecha: date
    km: Optional[int] = Field(default=None, gt=0, le=2_000_000)

    @field_validator("fecha")
    @classmethod
    def validar_fecha(cls, fecha: date) -> date:
        if fecha <= hoy():
            raise ValueError("La fecha tiene que ser posterior a hoy")
        if fecha > hoy() + MAXIMO:
            raise ValueError("La fecha no puede ser a más de 5 años")
        return fecha


class RecordatorioServiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trabajo: str
    fecha: date
    km: Optional[int] = None
    avisado_en: Optional[datetime] = None
    canal: Optional[str] = None


class RecordatoriosVehiculoResponse(BaseModel):
    # El plan del taller incluye los recordatorios.
    disponible: bool
    # Por dónde le llegaría hoy el aviso al dueño; null = no tiene ninguno.
    contacto: Optional[Literal["telegram", "email"]] = None
    items: list[RecordatorioServiceResponse] = []
