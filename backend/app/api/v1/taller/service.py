from datetime import datetime, timezone

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import imagenes
from app.core.config import UPLOADS_DIR
from app.core.funciones import FUNCION_MARCA_PROPIA, taller_tiene
from app.core.marca import LADO_LOGO_PX, RUTA_LOGOS, archivo_de_logo, nombre_de_logo
from app.db.session import CLAVE_TALLER
from app.models import ConfiguracionTaller, Taller, Usuario
from app.models.taller import TALLER_PRINCIPAL_ID
from app.schemas.taller import TallerResponse, TallerUpdate

# Valores por defecto al crear la fila (los mismos defaults del modelo).
_DEFAULTS = {
    "nombre": "Mi taller",
    "hora_apertura": "08:00",
    "hora_cierre": "18:00",
    "dias_garantia": 90,
}


def _taller_sesion(db: Session) -> int:
    """Taller de la sesión actual. Sin taller (plataforma o sistema) no hay datos que dar."""
    taller_id = db.info.get(CLAVE_TALLER)
    if taller_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tenés permisos para esta acción",
        )
    return taller_id


def _config_sesion(db: Session) -> ConfiguracionTaller:
    """La fila de configuración del taller de la sesión; la crea si falta."""
    taller_id = _taller_sesion(db)
    config = db.scalar(
        select(ConfiguracionTaller).where(ConfiguracionTaller.taller_id == taller_id)
    )
    if config is None:
        # ConfiguracionTaller no usa TallerMixin: el taller va explícito.
        config = ConfiguracionTaller(taller_id=taller_id, **_DEFAULTS)
        db.add(config)
        db.commit()
        db.refresh(config)
    return config


def _marca_disponible(db: Session, config: ConfiguracionTaller) -> bool:
    return taller_tiene(db, db.get(Taller, config.taller_id), FUNCION_MARCA_PROPIA)


def _a_response(db: Session, config: ConfiguracionTaller) -> TallerResponse:
    respuesta = TallerResponse.model_validate(config)
    # Cobro online propio: hoy solo el taller principal (docs/Plataforma.md, P3).
    respuesta.pago_online = config.taller_id == TALLER_PRINCIPAL_ID
    respuesta.marca_disponible = _marca_disponible(db, config)
    if not respuesta.marca_disponible:
        respuesta.marca_color = None
    elif config.marca_logo:
        respuesta.marca_logo_url = f"{RUTA_LOGOS}/{config.marca_logo}"
    return respuesta


def obtener(db: Session) -> TallerResponse:
    """Datos del taller de la sesión (cualquier usuario del taller; superadmin: 403)."""
    return _a_response(db, _config_sesion(db))


def actualizar(db: Session, usuario: Usuario, datos: TallerUpdate) -> TallerResponse:
    taller = _config_sesion(db)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(taller, campo, valor)

    # Es actualización parcial: el horario se valida sobre el resultado final,
    # no solo sobre los campos que vinieron en el pedido.
    if taller.hora_apertura and taller.hora_cierre and taller.hora_apertura >= taller.hora_cierre:
        raise HTTPException(
            status_code=422,
            detail="La hora de apertura tiene que ser antes que la de cierre",
        )

    taller.actualizado_por_id = usuario.id
    taller.actualizado_en = datetime.now(timezone.utc)
    db.commit()
    db.refresh(taller)
    return _a_response(db, taller)


# --- Marca propia ------------------------------------------------------------------


def _config_con_marca(db: Session) -> ConfiguracionTaller:
    config = _config_sesion(db)
    if not _marca_disponible(db, config):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Tu plan no incluye la marca propia.")
    return config


def _guardar_marca(db: Session, config: ConfiguracionTaller, usuario: Usuario, **campos) -> TallerResponse:
    for campo, valor in campos.items():
        setattr(config, campo, valor)
    config.actualizado_por_id = usuario.id
    config.actualizado_en = datetime.now(timezone.utc)
    db.commit()
    db.refresh(config)
    return _a_response(db, config)


def _borrar_archivo(nombre: str | None) -> None:
    archivo = archivo_de_logo(nombre) if nombre else None
    if archivo is not None:
        archivo.unlink(missing_ok=True)


def cambiar_color(db: Session, usuario: Usuario, color: str | None) -> TallerResponse:
    config = _config_con_marca(db)
    return _guardar_marca(db, config, usuario, marca_color=color.lower() if color else None)


def subir_logo(db: Session, usuario: Usuario, archivo: UploadFile) -> TallerResponse:
    config = _config_con_marca(db)
    contenido, extension = imagenes.procesar(
        archivo.file.read(imagenes.MAX_BYTES_IMAGEN + 1), LADO_LOGO_PX
    )
    anterior, nuevo = config.marca_logo, nombre_de_logo(extension)
    # Primero el archivo y al final borrar el viejo: nunca queda la fila sin logo.
    imagenes.guardar(contenido, UPLOADS_DIR / "logos" / nuevo)
    try:
        respuesta = _guardar_marca(db, config, usuario, marca_logo=nuevo)
    except Exception:
        _borrar_archivo(nuevo)
        raise
    _borrar_archivo(anterior)
    return respuesta


def quitar_logo(db: Session, usuario: Usuario) -> TallerResponse:
    config = _config_con_marca(db)
    anterior = config.marca_logo
    respuesta = _guardar_marca(db, config, usuario, marca_logo=None)
    _borrar_archivo(anterior)
    return respuesta
