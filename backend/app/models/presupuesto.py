from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tipos import FechaHoraUTC
from app.models.taller import TallerMixin

if TYPE_CHECKING:
    from app.models.orden import Orden
    from app.models.usuario import Usuario


class Presupuesto(TallerMixin, Base):
    """Lo que se le propuso al cliente y qué contestó. Una vez enviado no se modifica:
    un arreglo que aparece después va en otro presupuesto de la misma orden."""

    __tablename__ = "presupuestos"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('enviado', 'respondido', 'anulado')", name="ck_presupuestos_estado"
        ),
        UniqueConstraint("orden_id", "numero", name="uq_presupuestos_orden_numero"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    orden_id: Mapped[int] = mapped_column(
        ForeignKey("ordenes.id", name="fk_presupuestos_orden_id_ordenes"), nullable=False, index=True
    )
    numero: Mapped[int] = mapped_column(nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="enviado", index=True)
    # Lo que permitía el plan al enviarlo: cambiar de plan no cambia lo ya mandado.
    por_partes: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enviado_por_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", name="fk_presupuestos_enviado_por_id_usuarios"), nullable=False
    )
    enviado_en: Mapped[datetime] = mapped_column(
        FechaHoraUTC(), server_default=func.now(), nullable=False
    )
    # Aviso único si pasó un día sin respuesta.
    recordado_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)
    consulta: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consultado_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)
    respondido_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)
    # Quién lo cargó: la cuenta del cliente, o quien atendió si contestó por teléfono o en persona.
    respondido_por_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("usuarios.id", name="fk_presupuestos_respondido_por_id_usuarios"), nullable=True
    )
    medio: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    # NULL = hay una respuesta o una duda que el mostrador todavía no miró.
    visto_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)

    orden: Mapped["Orden"] = relationship()
    respondido_por: Mapped[Optional["Usuario"]] = relationship(foreign_keys=[respondido_por_id])
    items: Mapped[List["PresupuestoItem"]] = relationship(
        back_populates="presupuesto", order_by="PresupuestoItem.id", cascade="all, delete-orphan"
    )


class PresupuestoItem(Base):
    """Copia de la línea de la orden al momento de enviarla."""

    __tablename__ = "presupuesto_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    presupuesto_id: Mapped[int] = mapped_column(
        ForeignKey("presupuestos.id", name="fk_presupuesto_items_presupuesto_id_presupuestos"),
        nullable=False, index=True,
    )
    # NULL cuando la línea ya no está en la orden (por ejemplo, porque no la aceptó).
    detalle_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(
            "detalles_orden.id", name="fk_presupuesto_items_detalle_id_detalles_orden",
            ondelete="SET NULL",
        ),
        nullable=True, index=True,
    )
    descripcion: Mapped[str] = mapped_column(String(200), nullable=False)
    cantidad: Mapped[int] = mapped_column(nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    # NULL = todavía no contestó.
    aceptado: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    # Ids de las fotos que tenía el trabajo al enviarlo.
    fotos: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    presupuesto: Mapped["Presupuesto"] = relationship(back_populates="items")

    @property
    def subtotal(self) -> Decimal:
        return self.cantidad * self.precio_unitario
