"""Tipos de columna SQLAlchemy propios del proyecto.

Regla de fechas: todo instante (creado, pagado, entregado, aprobado...) es
``FechaHoraUTC``: ``timestamptz`` en Postgres, siempre UTC en Python. La única
excepción es la hora de los turnos (``FechaHoraTaller``): es una cita en la
grilla del taller y se guarda como hora de pared argentina, sin zona. La
conexión a Postgres fija ``timezone=UTC`` (app.db.session) para que ``now()``
y los casteos no dependan de la configuración del servidor.
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


class FechaHoraUTC(TypeDecorator):
    """DateTime que siempre devuelve un ``datetime`` con ``tzinfo=UTC``.

    SQLite no guarda la zona horaria: la columna sigue siendo DATETIME y se
    almacena la hora UTC en formato naive (igual que antes, no hace falta
    migración). En Postgres la columna es ``timestamptz`` y guarda el instante.

    - Al guardar: un datetime con zona se pasa a UTC; uno naive se asume UTC.
    - Al leer: un naive se asume UTC; uno con zona se pasa a UTC.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None or not isinstance(value, datetime):
            return value
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        else:
            value = value.astimezone(timezone.utc)
        if dialect.name == "sqlite":
            # SQLite no guarda la zona: queda la hora UTC en formato naive.
            return value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is None or not isinstance(value, datetime):
            return value
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


try:
    ZONA_TALLER = ZoneInfo("America/Argentina/Buenos_Aires")
except ZoneInfoNotFoundError:  # sin base de zonas: UTC-3 fijo (sin horario de verano)
    ZONA_TALLER = timezone(timedelta(hours=-3), "ART")


class FechaHoraTaller(TypeDecorator):
    """Hora de pared del taller (Argentina), sin zona: ``timestamp`` en Postgres.

    Es la hora de un turno tal como se ve en la grilla ("el jueves a las
    10:00"): se guarda y se devuelve naive, así la API la entrega como
    ``2026-12-10T10:00:00`` y el calendario la filtra con límites locales.

    - Al guardar: un datetime con zona se pasa a hora argentina y se le saca
      la zona; uno naive ya es hora del taller.
    - Al leer: naive (si un driver la trae con zona, se pasa a hora argentina).
    """

    impl = DateTime(timezone=False)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if isinstance(value, datetime) and value.tzinfo is not None:
            return value.astimezone(ZONA_TALLER).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if isinstance(value, datetime) and value.tzinfo is not None:
            return value.astimezone(ZONA_TALLER).replace(tzinfo=None)
        return value
