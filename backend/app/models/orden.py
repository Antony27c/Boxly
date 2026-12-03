from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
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
    from app.models.cliente import Cliente
    from app.models.detalle_orden import DetalleOrden
    from app.models.imagen_orden import ImagenOrden
    from app.models.notificacion import Notificacion
    from app.models.pago import Pago
    from app.models.usuario import Usuario
    from app.models.vehiculo import Vehiculo


class Orden(TallerMixin, Base):
    """Orden de trabajo: el registro central de una reparación (DER §3.4).

    Tiene DOS relaciones hacia Usuario: creado_por_id (quién la registró) y
    mecanico_id (quién la tiene asignada). Por eso cada relationship() lleva
    foreign_keys explícito.
    """

    __tablename__ = "ordenes"

    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendiente', 'ingresado', 'en_diagnostico', "
            "'esperando_repuestos', 'listo', 'entregado', 'cancelado')",
            name="ck_ordenes_estado_valido",
        ),
        # La numeración OT- es propia de cada taller.
        UniqueConstraint("taller_id", "codigo", name="uq_ordenes_taller_codigo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), nullable=False, index=True)
    vehiculo_id: Mapped[int] = mapped_column(ForeignKey("vehiculos.id"), nullable=False, index=True)
    creado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    mecanico_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True, index=True
    )
    codigo: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True
    )
    estado: Mapped[str] = mapped_column(String(30), default="pendiente", nullable=False, index=True)
    descripcion_ingreso: Mapped[str] = mapped_column(Text, nullable=False)
    diagnostico: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    costo_estimado: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    costo_final: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    cobro_estado: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    monto_propuesto: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    cobro_propuesto_por_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True
    )
    cobro_aprobado_por_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True
    )
    cobro_aprobado_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)
    fecha_ingreso: Mapped[datetime] = mapped_column(
        FechaHoraUTC(), server_default=func.now(), nullable=False, index=True
    )
    fecha_estimada_entrega: Mapped[Optional[datetime]] = mapped_column(
        FechaHoraUTC(), nullable=True
    )
    fecha_entrega: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)

    cliente: Mapped["Cliente"] = relationship(back_populates="ordenes")
    vehiculo: Mapped["Vehiculo"] = relationship(back_populates="ordenes")
    creado_por: Mapped["Usuario"] = relationship(
        foreign_keys=[creado_por_id], back_populates="ordenes_creadas"
    )
    mecanico: Mapped[Optional["Usuario"]] = relationship(
        foreign_keys=[mecanico_id], back_populates="ordenes_asignadas"
    )
    cobro_propuesto_por: Mapped[Optional["Usuario"]] = relationship(
        foreign_keys=[cobro_propuesto_por_id]
    )
    cobro_aprobado_por: Mapped[Optional["Usuario"]] = relationship(
        foreign_keys=[cobro_aprobado_por_id]
    )
    detalles: Mapped[List["DetalleOrden"]] = relationship(back_populates="orden")
    historial_estados: Mapped[List["Historial_estado"]] = relationship(
        back_populates="orden"
    )
    pagos: Mapped[List["Pago"]] = relationship(
        back_populates="orden", order_by="Pago.id"
    )
    imagenes: Mapped[List["ImagenOrden"]] = relationship(
        back_populates="orden", order_by="ImagenOrden.id"
    )
    notificaciones: Mapped[List["Notificacion"]] = relationship(
        back_populates="orden", order_by="Notificacion.id"
    )

    @property
    def mecanico_nombre(self) -> Optional[str]:
        if self.mecanico is None:
            return None
        return f"{self.mecanico.apellido}, {self.mecanico.nombre}"

    @property
    def cliente_nombre(self) -> Optional[str]:
        if self.cliente is None:
            return None
        return f"{self.cliente.apellido}, {self.cliente.nombre}"

    @property
    def vehiculo_patente(self) -> Optional[str]:
        return self.vehiculo.patente if self.vehiculo else None

    @property
    def vehiculo_marca(self) -> Optional[str]:
        return self.vehiculo.marca if self.vehiculo else None

    @property
    def vehiculo_modelo(self) -> Optional[str]:
        return self.vehiculo.modelo if self.vehiculo else None

    @property
    def cobro_propuesto_por_nombre(self) -> Optional[str]:
        u = self.cobro_propuesto_por
        return f"{u.apellido}, {u.nombre}" if u else None

    @property
    def cobro_aprobado_por_nombre(self) -> Optional[str]:
        u = self.cobro_aprobado_por
        return f"{u.apellido}, {u.nombre}" if u else None

    @property
    def pagada(self) -> bool:
        return any(pago.estado == "aprobado" for pago in self.pagos)


class Historial_estado(Base):
    """Auditoría de cambios de estado de una orden (DER §3.8)."""

    __tablename__ = "historial_estado"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    orden_id: Mapped[int] = mapped_column(ForeignKey("ordenes.id"), nullable=False, index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    estado_anterior: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    estado_nuevo: Mapped[str] = mapped_column(String(30), nullable=False)
    comentario: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fecha: Mapped[datetime] = mapped_column(
        FechaHoraUTC(), server_default=func.now(), nullable=False
    )

    orden: Mapped["Orden"] = relationship(back_populates="historial_estados")
    usuario: Mapped["Usuario"] = relationship()
