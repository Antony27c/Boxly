from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tipos import FechaHoraTaller, FechaHoraUTC
from app.models.taller import TallerMixin

if TYPE_CHECKING:
    from app.models.cliente import Cliente
    from app.models.usuario import Usuario
    from app.models.vehiculo import Vehiculo


class Turno(TallerMixin, Base):
    """Turno agendado por un Cliente para traer un Vehículo al taller."""

    __tablename__ = "turnos"

    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendiente', 'confirmado', 'en_taller', "
            "'completado', 'cancelado', 'asistio')",
            name="ck_turnos_estado_valido",
        ),
        # Un auto por horario en cada taller (con o sin mecánico asignado):
        # respalda el chequeo de turnos/service.py ante altas simultáneas.
        Index(
            "uq_turnos_taller_fecha_hora",
            "taller_id",
            "fecha_hora",
            unique=True,
            sqlite_where=text("estado <> 'cancelado'"),
            postgresql_where=text("estado <> 'cancelado'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), nullable=False, index=True)
    vehiculo_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vehiculos.id"), nullable=True
    )
    registrado_por_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id"), nullable=False
    )
    # Mecánico que va a atender el turno (opcional, contrato S7 D8)
    mecanico_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("usuarios.id", name="fk_turnos_mecanico_id_usuarios"), nullable=True, index=True
    )
    # Hora de pared del taller (sin zona): ver FechaHoraTaller.
    fecha_hora: Mapped[datetime] = mapped_column(FechaHoraTaller(), nullable=False, index=True)
    # DER §3.7: pendiente | confirmado | cancelado | asistio
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="pendiente")
    motivo: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    notas: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Cuándo se le recordó al cliente (scripts/recordar_turnos.py). NULL = todavía no.
    recordatorio_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)

    cliente: Mapped["Cliente"] = relationship(back_populates="turnos")
    vehiculo: Mapped[Optional["Vehiculo"]] = relationship(back_populates="turnos")
    # foreign_keys explícito porque registrado_por_id y mecanico_id apuntan a usuarios
    registrado_por: Mapped["Usuario"] = relationship(
        foreign_keys=[registrado_por_id], back_populates="turnos_registrados"
    )
    mecanico: Mapped[Optional["Usuario"]] = relationship(foreign_keys=[mecanico_id])
