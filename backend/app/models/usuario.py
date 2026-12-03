import enum
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, false, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.tipos import FechaHoraUTC

if TYPE_CHECKING:
    from app.models.cliente import Cliente
    from app.models.orden import Orden
    from app.models.turno import Turno


class RolUsuario(str, enum.Enum):
    superadmin = "superadmin"
    administrador = "administrador"
    recepcion = "recepcion"
    mecanico = "mecanico"
    cliente = "cliente"


ROLES_PERSONAL = (RolUsuario.administrador, RolUsuario.recepcion, RolUsuario.mecanico)


def es_admin(usuario: "Usuario") -> bool:
    """Administrador del taller. El superadmin no opera dentro de los talleres."""
    return usuario.rol == RolUsuario.administrador


class Usuario(Base):
    """Usuario interno del taller (login + roles). Sprint 1 — Antonio."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(80), nullable=False)
    apellido: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # Se copia en el claim "tv" del JWT: al cambiar la contraseña sube y los
    # tokens emitidos antes quedan inválidos.
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    rol: Mapped[RolUsuario] = mapped_column(
        Enum(RolUsuario, name="rol_usuario", native_enum=False),
        nullable=False,
        default=RolUsuario.recepcion,
    )
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Entró con una contraseña temporal (alta de taller o restablecimiento): hasta
    # que elija la suya solo puede ver su perfil, cambiar la clave y salir.
    debe_cambiar_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # Taller al que pertenece. NULL solo para el superadmin (operador de la plataforma).
    taller_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("talleres.id", name="fk_usuarios_taller_id_talleres"),
        nullable=True,
        index=True,
    )
    cliente_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clientes.id", name="fk_usuarios_cliente_id_clientes"),
        unique=True,
        nullable=True,
    )
    creado_en: Mapped[datetime] = mapped_column(
        FechaHoraUTC(),
        server_default=func.now(),
        nullable=False,
    )
    actualizado_en: Mapped[datetime | None] = mapped_column(
        FechaHoraUTC(),
        onupdate=func.now(),
        nullable=True,
    )

    # Un Usuario puede haber CREADO muchas órdenes y también estar ASIGNADO
    # como mecánico en otras. foreign_keys explícito porque ambas FK de
    # Orden apuntan a esta misma tabla.
    ordenes_creadas: Mapped[List["Orden"]] = relationship(
        "Orden", foreign_keys="Orden.creado_por_id", back_populates="creado_por"
    )
    ordenes_asignadas: Mapped[List["Orden"]] = relationship(
        "Orden", foreign_keys="Orden.mecanico_id", back_populates="mecanico"
    )
    turnos_registrados: Mapped[List["Turno"]] = relationship(
        "Turno", foreign_keys="Turno.registrado_por_id", back_populates="registrado_por"
    )
    cliente: Mapped[Optional["Cliente"]] = relationship("Cliente")
