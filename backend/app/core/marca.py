"""Marca propia del taller (función ``marca_propia``): logo y color en lo que ve su cliente."""
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select

from app.core.config import UPLOADS_DIR, get_settings
from app.core.funciones import FUNCION_MARCA_PROPIA, taller_tiene

LADO_LOGO_PX = 600
RUTA_LOGOS = "/api/v1/publico/logos"
_NOMBRE_LOGO = re.compile(r"[0-9a-f]{32}\.(?:png|jpg)")
_CONTRASTE_TEXTO = 4.5


@dataclass(frozen=True)
class Marca:
    nombre: str
    color: str | None = None  # "#rrggbb", ya legible con texto blanco encima
    logo_url: str | None = None  # absoluta: los correos se leen fuera de Boxly


def nombre_de_logo(extension: str) -> str:
    return f"{uuid.uuid4().hex}{extension}"


def archivo_de_logo(nombre: str) -> Path | None:
    """El archivo en disco, o None si el nombre no es de un logo o ya no existe."""
    if not _NOMBRE_LOGO.fullmatch(nombre):
        return None
    archivo = UPLOADS_DIR / "logos" / nombre
    return archivo if archivo.is_file() else None


def _luminancia(rgb: tuple[int, ...]) -> float:
    canales = [c / 255 for c in rgb]
    lineal = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]


def color_legible(color: str) -> str:
    """El color, oscurecido lo justo para que el texto blanco se lea encima."""
    rgb = tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))
    while 1.05 / (_luminancia(rgb) + 0.05) < _CONTRASTE_TEXTO:
        rgb = tuple(int(c * 0.95) for c in rgb)
    return "#" + "".join(f"{c:02x}" for c in rgb)


def marca_del_taller(db, taller_id: int) -> Marca | None:
    """None si el plan no incluye la marca o el taller no cargó ni logo ni color."""
    from app.models import ConfiguracionTaller, Taller

    config = db.scalar(select(ConfiguracionTaller).where(ConfiguracionTaller.taller_id == taller_id))
    if config is None or not (config.marca_color or config.marca_logo):
        return None
    if not taller_tiene(db, db.get(Taller, taller_id), FUNCION_MARCA_PROPIA):
        return None
    settings = get_settings()
    base = (settings.backend_public_url or settings.frontend_url).rstrip("/")
    return Marca(
        nombre=config.nombre,
        color=color_legible(config.marca_color) if config.marca_color else None,
        logo_url=f"{base}{RUTA_LOGOS}/{config.marca_logo}" if config.marca_logo else None,
    )


def con_marca(db, taller_id: int) -> dict:
    """Argumento extra para las funciones de correo: vacío si no hay marca que aplicar."""
    marca = marca_del_taller(db, taller_id)
    return {"marca": marca} if marca else {}
