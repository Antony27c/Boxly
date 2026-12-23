from datetime import date, datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Date, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tipos import FechaHoraUTC
from app.models.taller import TallerMixin

if TYPE_CHECKING:
    from app.models.vehiculo import Vehiculo


class RecordatorioService(TallerMixin, Base):
    """Próximo trabajo que le toca a un vehículo. Boxly le avisa al dueño unos días antes.

    Se programa por fecha: los km son informativos, porque entre visitas el taller
    no sabe cuánto anduvo el auto.
    """

    __tablename__ = "recordatorios_service"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehiculo_id: Mapped[int] = mapped_column(
        ForeignKey(
            "vehiculos.id", name="fk_recordatorios_service_vehiculo_id_vehiculos", ondelete="CASCADE"
        ),
        nullable=False,
        index=True,
    )
    trabajo: Mapped[str] = mapped_column(String(120), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    km: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # NULL = todavía no se avisó.
    avisado_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)
    canal: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        FechaHoraUTC(), server_default=func.now(), nullable=False
    )

    vehiculo: Mapped["Vehiculo"] = relationship()
