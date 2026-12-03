"""Días argentinos contra fechas guardadas en UTC.

``Orden.fecha_ingreso``, ``Orden.fecha_entrega``, ``Pago.fecha_pago`` y el
resto de los instantes son ``FechaHoraUTC`` (regla en app.db.tipos). Para
filtrarlos por "días del taller" hay que pasar los límites del día argentino a
UTC: una orden entregada a las 22:00 en Argentina es la 01:00 UTC del día
siguiente y tiene que caer en su día. Los límites salen naive en UTC, que es
como ``FechaHoraUTC`` interpreta un valor sin zona.

(Los turnos son distintos: ``Turno.fecha_hora`` es ``FechaHoraTaller``, la hora
de pared del taller, y se filtra con límites locales.)
"""

from datetime import date, datetime, time, timedelta, timezone

from app.core.suscripcion import ZONA_ARGENTINA


def inicio_del_dia_utc(dia: date) -> datetime:
    """00:00 de ``dia`` en Argentina, como datetime UTC naive."""
    inicio = datetime.combine(dia, time.min, tzinfo=ZONA_ARGENTINA)
    return inicio.astimezone(timezone.utc).replace(tzinfo=None)


def limites_dias_utc(desde: date, hasta: date) -> tuple[datetime, datetime]:
    """Intervalo ``[inicio, fin)`` en UTC naive que cubre los días argentinos
    ``desde`` a ``hasta``, ambos inclusive."""
    return inicio_del_dia_utc(desde), inicio_del_dia_utc(hasta + timedelta(days=1))
