from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from fastapi.responses import FileResponse

from app.api.v1.publico import service
from app.core.dependencies import DbSession
from app.core.marca import archivo_de_logo
from app.schemas.publico import ContactoCreate, ContactoRespuesta, PlanPublico

# Tarea L5: planes públicos y formulario de contacto (docs/Landing.md).
# Sin autenticación: no dependen de get_current_user, así que la sesión queda sin
# contexto de taller (y los planes y las solicitudes no son datos de un taller).
router = APIRouter(prefix="/publico", tags=["Público"])


@router.get(
    "/planes",
    response_model=list[PlanPublico],
    summary="Planes activos ordenados por precio",
)
def listar_planes(db: DbSession) -> list[PlanPublico]:
    return service.planes_activos(db)


@router.post(
    "/contacto",
    response_model=ContactoRespuesta,
    status_code=status.HTTP_201_CREATED,
    summary="Pedido de demo desde la landing",
)
def enviar_contacto(
    data: ContactoCreate, request: Request, db: DbSession, tareas: BackgroundTasks
) -> ContactoRespuesta:
    service.registrar_contacto(db, data, request, tareas)
    return ContactoRespuesta()


@router.get("/logos/{nombre}", response_class=FileResponse, summary="Logo de un taller con marca propia")
def logo_de_taller(nombre: str) -> FileResponse:
    # Público a propósito: lo muestran los correos. El nombre es al azar y cambia con cada logo.
    archivo = archivo_de_logo(nombre)
    if archivo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Logo no encontrado")
    return FileResponse(
        archivo,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=86400"},
    )
