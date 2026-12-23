from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.tipos import FechaHoraUTC
from app.models.taller import TallerMixin


class VinculoTelegram(TallerMixin, Base):
    """Chat de Telegram donde un cliente pidió recibir los avisos de su taller.

    El bot no puede escribirle primero a nadie: el cliente pide un enlace en su
    portal (guarda acá el hash del código) y al abrirlo el bot recibe ese código y
    completa ``chat_id``. Un mismo chat puede tener varios vínculos, uno por taller.
    """

    __tablename__ = "vinculos_telegram"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id", name="fk_vinculos_telegram_cliente_id_clientes", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    # NULL = pidió el enlace pero todavía no lo abrió. Los ids no entran en 32 bits.
    chat_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    # SHA-256 del código del enlace: de un solo uso y con vencimiento.
    codigo_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, unique=True)
    codigo_vence_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)
    vinculado_en: Mapped[Optional[datetime]] = mapped_column(FechaHoraUTC(), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        FechaHoraUTC(), server_default=func.now(), nullable=False
    )
