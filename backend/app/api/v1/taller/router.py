from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.v1.taller import service
from app.core.dependencies import CurrentUser, DbSession, require_roles
from app.models import Usuario
from app.models.usuario import RolUsuario
from app.schemas.taller import MarcaColorUpdate, TallerResponse, TallerUpdate

# Datos del taller de la sesión (contrato en docs/Plataforma.md, P3): lectura
# para cualquier usuario del taller, edición solo del administrador. El
# superadmin recibe 403 salvo en modo soporte (lo resuelve P2 en dependencies).
router = APIRouter(prefix="/taller", tags=["Taller"])

AdminTallerUser = Annotated[
    Usuario, Depends(require_roles(RolUsuario.administrador))
]


@router.get("", response_model=TallerResponse, summary="Datos del taller")
def obtener_taller(db: DbSession, usuario: CurrentUser) -> TallerResponse:
    return service.obtener(db)


@router.put("", response_model=TallerResponse, summary="Actualizar datos del taller")
def actualizar_taller(
    datos: TallerUpdate, db: DbSession, usuario: AdminTallerUser
) -> TallerResponse:
    return service.actualizar(db, usuario, datos)


@router.put("/marca", response_model=TallerResponse, summary="Color de la marca del taller")
def cambiar_color(
    datos: MarcaColorUpdate, db: DbSession, usuario: AdminTallerUser
) -> TallerResponse:
    return service.cambiar_color(db, usuario, datos.color)


@router.post("/logo", response_model=TallerResponse, summary="Subir el logo del taller")
def subir_logo(
    db: DbSession, usuario: AdminTallerUser, archivo: Annotated[UploadFile, File()]
) -> TallerResponse:
    return service.subir_logo(db, usuario, archivo)


@router.delete("/logo", response_model=TallerResponse, summary="Quitar el logo del taller")
def quitar_logo(db: DbSession, usuario: AdminTallerUser) -> TallerResponse:
    return service.quitar_logo(db, usuario)
