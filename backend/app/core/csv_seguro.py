"""Escritura de CSV sin inyección de fórmulas.

Excel, LibreOffice y Google Sheets interpretan como fórmula una celda que
empieza con ``=``, ``+``, ``-`` o ``@`` (y también con tab o CR delante). Excel
también la evalúa si hay espacios antes del signo (``"  =1+1"``). Los
CSV que exporta Boxly llevan datos que escribió cualquiera (un email intentado
en el login, el nombre de un cliente), así que toda celda de texto peligrosa se
antepone con ``'``: la planilla la muestra como texto y no la ejecuta.

Todos los CSV del backend se arman con ``generar_csv``.
"""
import csv
import io
from collections.abc import Iterable, Sequence

_INICIOS_PELIGROSOS = ("=", "+", "-", "@", "\t", "\r")


def neutralizar_celda(valor):
    """Texto que la planilla tomaría como fórmula → con ``'`` adelante.

    Los números quedan como están: un ``-5`` numérico no es una fórmula y
    prefijarlo rompería la columna.
    """
    if isinstance(valor, str) and valor.lstrip(" ").startswith(_INICIOS_PELIGROSOS):
        return "'" + valor
    return valor


def generar_csv(encabezado: Sequence, filas: Iterable[Sequence]) -> str:
    """CSV completo (encabezado + filas) con cada celda neutralizada."""
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow([neutralizar_celda(v) for v in encabezado])
    for fila in filas:
        escritor.writerow([neutralizar_celda(v) for v in fila])
    return salida.getvalue()
