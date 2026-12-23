from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.clientes import repository as clientes_repository
from app.api.v1.vehiculos import repository
from app.schemas.orden import OrdenResponse
from app.schemas.paginacion import ParametrosPagina
from app.schemas.vehiculo import VehiculoCreate, VehiculoResponse, VehiculoUpdate


def _to_response(vehiculo) -> VehiculoResponse:
    respuesta = VehiculoResponse.model_validate(vehiculo)
    cliente = vehiculo.cliente
    if cliente is not None:
        respuesta.cliente_nombre = f"{cliente.apellido}, {cliente.nombre}"
    return respuesta


def obtener_o_404(db: Session, vehiculo_id: int, mecanico_id: int | None = None):
    vehiculo = repository.get_by_id(db, vehiculo_id)
    if vehiculo is None or (
        mecanico_id is not None
        and not repository.list_ordenes(db, vehiculo_id, mecanico_id=mecanico_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehículo no encontrado",
        )
    return vehiculo


def _validar_cliente(db: Session, cliente_id: int) -> None:
    if clientes_repository.get_by_id(db, cliente_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos ese cliente.",
        )


def _validar_patente_unica(db: Session, patente: str, excluir_id: int | None) -> None:
    repetido = repository.get_by_patente(db, patente)
    if repetido and repetido.id != excluir_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya hay un vehículo cargado con esa patente.",
        )


def list_vehiculos(
    db: Session,
    *,
    cliente_id: int | None = None,
    mecanico_id: int | None = None,
    q: str | None = None,
    pagina: ParametrosPagina | None = None,
) -> tuple[list[VehiculoResponse], int]:
    vehiculos = repository.list_vehiculos(
        db, cliente_id=cliente_id, mecanico_id=mecanico_id, q=q, pagina=pagina
    )
    total = repository.contar_vehiculos(
        db, cliente_id=cliente_id, mecanico_id=mecanico_id, q=q
    )
    return [_to_response(v) for v in vehiculos], total


def get_vehiculo(
    db: Session, vehiculo_id: int, mecanico_id: int | None = None
) -> VehiculoResponse:
    return _to_response(obtener_o_404(db, vehiculo_id, mecanico_id))


def historial_ordenes(
    db: Session, vehiculo_id: int, mecanico_id: int | None = None
) -> list[OrdenResponse]:
    obtener_o_404(db, vehiculo_id, mecanico_id)
    ordenes = repository.list_ordenes(db, vehiculo_id, mecanico_id=mecanico_id)
    # `mecanico_id` viene de filtro_mecanico: solo está para el mecánico, que no
    # ve dinero. La marca va sobre la respuesta ya validada y no sobre el ORM:
    # un atributo suelto en la instancia del ORM se pierde si la sesión la
    # vuelve a cargar, y FastAPI no revalida una instancia de su response_model.
    sin_dinero = mecanico_id is not None
    respuestas = [OrdenResponse.model_validate(o) for o in ordenes]
    for respuesta in respuestas:
        respuesta.sin_dinero = sin_dinero
    return respuestas


def create_vehiculo(db: Session, data: VehiculoCreate) -> VehiculoResponse:
    payload = data.model_dump()
    _validar_cliente(db, payload["cliente_id"])
    _validar_patente_unica(db, payload["patente"], excluir_id=None)
    return _to_response(repository.create(db, payload))


def update_vehiculo(
    db: Session, vehiculo_id: int, data: VehiculoUpdate
) -> VehiculoResponse:
    vehiculo = obtener_o_404(db, vehiculo_id)

    payload = data.model_dump(exclude_unset=True)
    if "cliente_id" in payload:
        _validar_cliente(db, payload["cliente_id"])
    if "patente" in payload:
        _validar_patente_unica(db, payload["patente"], excluir_id=vehiculo.id)

    return _to_response(repository.update(db, vehiculo, payload))


def delete_vehiculo(db: Session, vehiculo_id: int) -> None:
    vehiculo = obtener_o_404(db, vehiculo_id)

    if repository.contar_ordenes(db, vehiculo.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar: el vehículo tiene órdenes asociadas.",
        )
    repository.delete(db, vehiculo)
