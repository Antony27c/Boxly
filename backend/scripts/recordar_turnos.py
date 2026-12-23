"""
Recuerda por Telegram los turnos de mañana a los clientes que activaron los avisos.

Pensado para correr una vez por hora desde el cron del servidor. Solo manda entre las
18 y las 21 de Argentina, sin importar la zona del servidor, y una sola vez por turno;
si Telegram falla, lo reintenta en la pasada siguiente.

Uso (desde la carpeta backend/):

    python -m scripts.recordar_turnos          # respeta el horario
    python -m scripts.recordar_turnos --ahora  # manda los de mañana ya mismo
"""
import sys

from app.api.v1.telegram.recordatorios import en_horario, recordar_turnos_de_manana
from app.core import telegram

if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--ahora"]):
        sys.exit(__doc__)
    if not telegram.configurado():
        sys.exit("Faltan TELEGRAM_BOT_TOKEN y TELEGRAM_BOT_USERNAME")
    if sys.argv[1:] or en_horario():
        enviados, fallidos = recordar_turnos_de_manana()
        print(f"Recordatorios enviados: {enviados}. Fallidos: {fallidos}.")
