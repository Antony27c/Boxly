from datetime import datetime

from pydantic import BaseModel


class MiTelegramResponse(BaseModel):
    # Hay bot configurado y el plan del taller incluye los avisos.
    disponible: bool
    vinculado: bool


class EnlaceTelegramResponse(BaseModel):
    url: str
    vence_en: datetime
