from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tipos import FechaHoraUTC

if TYPE_CHECKING:
    from app.models.orden import Orden
    from app.models.usuario import Usuario


class ImagenOrden(Base):
    """Foto de una orden, asociada a la etapa en la que se sacó."""

    __tablename__ = "imagenes_orden"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    orden_id: Mapped[int] = mapped_column(ForeignKey("ordenes.id"), nullable=False, index=True)
    etapa: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    # El trabajo que muestra, para que el cliente la vea en el presupuesto.
    detalle_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(
            "detalles_orden.id", name="fk_imagenes_orden_detalle_id_detalles_orden", ondelete="SET NULL"
        ),
        nullable=True, index=True,
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    usuario_id: Mapped[Optional[int]] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    fecha: Mapped[datetime] = mapped_column(FechaHoraUTC(), server_default=func.now(), nullable=False)

    orden: Mapped["Orden"] = relationship(back_populates="imagenes")
    usuario: Mapped[Optional["Usuario"]] = relationship()

    @property
    def usuario_nombre(self) -> Optional[str]:
        if self.usuario is None:
            return None
        return f"{self.usuario.apellido}, {self.usuario.nombre}"
