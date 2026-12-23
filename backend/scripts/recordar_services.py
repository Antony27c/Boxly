"""
Avisa a los clientes el próximo service de su auto, 7 días antes, por Telegram o correo.

Pensado para correr una vez por hora desde el cron del servidor. Solo manda entre las
10 y las 13 de Argentina y una sola vez por recordatorio; si el envío falla, lo
reintenta en la pasada siguiente.

Uso (desde la carpeta backend/):

    python -m scripts.recordar_services          # respeta el horario
    python -m scripts.recordar_services --ahora  # manda ya mismo los que correspondan
"""
import sys

from app.api.v1.recordatorios_service.envio import en_horario, enviar_pendientes

if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--ahora"]):
        sys.exit(__doc__)
    if sys.argv[1:] or en_horario():
        enviados, fallidos = enviar_pendientes()
        print(f"Recordatorios de service enviados: {enviados}. Fallidos: {fallidos}.")
