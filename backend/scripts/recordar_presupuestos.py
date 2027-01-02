"""
Le recuerda al cliente, una sola vez, el presupuesto que lleva un día sin responder.

Pensado para correr una vez por hora desde el cron del servidor. Solo manda entre las
10 y las 20 de Argentina.

Uso (desde la carpeta backend/):

    python -m scripts.recordar_presupuestos          # respeta el horario
    python -m scripts.recordar_presupuestos --ahora  # manda ya mismo los que correspondan
"""
import sys

from app.api.v1.presupuestos.recordatorios import en_horario, recordar

if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--ahora"]):
        sys.exit(__doc__)
    if sys.argv[1:] or en_horario():
        print(f"Presupuestos recordados: {recordar()}.")
