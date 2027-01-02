from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_serializer

from app.core.imagenes import firmar_url


class ImagenOrdenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    orden_id: int
    etapa: Optional[str] = None
    detalle_id: Optional[int] = None
    url: str
    usuario_id: Optional[int] = None
    usuario_nombre: Optional[str] = None
    fecha: datetime

    # La fila guarda la ruta cruda; hacia afuera sale siempre firmada y con
    # vencimiento (los estáticos de /uploads no son públicos).
    @field_serializer("url")
    def _url_firmada(self, url: str) -> str:
        return firmar_url(url)
