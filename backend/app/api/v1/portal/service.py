from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.ordenes.service import orden_service
from app.api.v1.pagos.motivos import cargar_motivos
from app.api.v1.pagos.service import puede_pagar
from app.api.v1.portal import repository
from app.api.v1.presupuestos import service as presupuestos_service
from app.api.v1.vehiculos import repository as vehiculos_repository
from app.models.orden import Orden
from app.models.usuario import Usuario
from app.schemas.orden import ESTADOS_ORDEN as ETAPAS
from app.schemas.pago import PagoResponse
from app.schemas.portal import (
    EtapaResponse,
    MiOrdenDetalle,
    MiOrdenResumen,
    MiVehiculoResponse,
    OrdenActivaResumen,
    PasoResponse,
    VehiculoResumen,
)

CAMINO = ("pendiente", "ingresado", "en_diagnostico", "esperando_repuestos", "listo", "entregado")
OPCIONALES = {"esperando_repuestos"}
CERRADOS = {"entregado", "cancelado"}


def _cliente_id(usuario: Usuario) -> int:
    """cliente_id de la cuenta logueada; 403 si no está vinculada a un cliente."""
    if usuario.cliente_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tu usuario no está vinculado a un cliente",
        )
    return usuario.cliente_id


def _nombre(codigo: str) -> str:
    return ETAPAS.get(codigo, (codigo, ""))[0]


def _etapa(codigo: str) -> EtapaResponse:
    nombre, descripcion = ETAPAS.get(codigo, (codigo, ""))
    return EtapaResponse(codigo=codigo, nombre=nombre, descripcion=descripcion)


def _paso(codigo: str, estado: str) -> PasoResponse:
    return PasoResponse(codigo=codigo, nombre=_nombre(codigo), estado=estado)


def _armar_pasos(orden: Orden) -> list[PasoResponse]:
    historial = sorted(orden.historial_estados, key=lambda h: (h.fecha, h.id))
    visitados = {h.estado_nuevo for h in historial}
    cancelado = orden.estado == "cancelado"
    if cancelado:
        cancelaciones = [h for h in historial if h.estado_nuevo == "cancelado"]
        ultimo = cancelaciones[-1].estado_anterior if cancelaciones else None
        hasta = CAMINO.index(ultimo) if ultimo in CAMINO else 0
    else:
        hasta = CAMINO.index(orden.estado) if orden.estado in CAMINO else 0

    pasos = []
    for indice, codigo in enumerate(CAMINO):
        salteado = codigo in OPCIONALES and codigo not in visitados
        if cancelado:
            estado = "completado" if indice <= hasta and not salteado else "omitido"
        elif indice < hasta:
            estado = "omitido" if salteado else "completado"
        elif indice == hasta:
            estado = "actual"
        else:
            estado = "pendiente"
        pasos.append(_paso(codigo, estado))
    if cancelado:
        pasos.append(_paso("cancelado", "actual"))
    return pasos


def _resumen(orden: Orden) -> MiOrdenResumen:
    return MiOrdenResumen(
        id=orden.id,
        codigo=orden.codigo,
        estado=orden.estado,
        vehiculo_id=orden.vehiculo_id,
        vehiculo_patente=orden.vehiculo.patente,
        vehiculo_marca=orden.vehiculo.marca,
        vehiculo_modelo=orden.vehiculo.modelo,
        fecha_ingreso=orden.fecha_ingreso,
        fecha_estimada_entrega=orden.fecha_estimada_entrega,
        costo_final=orden.costo_final,
        pagada=orden.pagada,
    )


def list_mis_vehiculos(db: Session, usuario: Usuario) -> list[MiVehiculoResponse]:
    cliente_id = _cliente_id(usuario)
    ordenes = repository.list_ordenes(db, cliente_id)
    respuesta = []
    for vehiculo in vehiculos_repository.list_vehiculos(db, cliente_id=cliente_id):
        propias = [o for o in ordenes if o.vehiculo_id == vehiculo.id]
        activa = next((o for o in propias if o.estado not in CERRADOS), None)
        item = MiVehiculoResponse.model_validate(vehiculo)
        item.orden_activa = OrdenActivaResumen.model_validate(activa) if activa else None
        item.ordenes_total = len(propias)
        respuesta.append(item)
    return respuesta


def list_mis_ordenes(
    db: Session, usuario: Usuario, *, vehiculo_id: int | None = None
) -> list[MiOrdenResumen]:
    ordenes = repository.list_ordenes_resumen(
        db, _cliente_id(usuario), vehiculo_id=vehiculo_id
    )
    return [_resumen(o) for o in ordenes]


def get_mi_orden(db: Session, usuario: Usuario, orden_id: int) -> MiOrdenDetalle:
    orden = repository.get_orden(db, _cliente_id(usuario), orden_id)
    if orden is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Orden no encontrada",
        )
    cargar_motivos(db, orden.pagos[-1:])
    detalles = orden_service.listar_detalles(db, orden.id)
    lineas_a_cotizar = sum(1 for d in detalles if d.a_cotizar)
    return MiOrdenDetalle(
        id=orden.id,
        codigo=orden.codigo,
        estado=orden.estado,
        descripcion_ingreso=orden.descripcion_ingreso,
        diagnostico=orden.diagnostico,
        mecanico_nombre=orden.mecanico_nombre,
        costo_estimado=orden.costo_estimado,
        costo_final=orden.costo_final,
        fecha_ingreso=orden.fecha_ingreso,
        fecha_estimada_entrega=orden.fecha_estimada_entrega,
        fecha_entrega=orden.fecha_entrega,
        vehiculo=VehiculoResumen.model_validate(orden.vehiculo),
        etapa_actual=_etapa(orden.estado),
        pasos=_armar_pasos(orden),
        historial=orden_service.obtener_historial_orden(db, orden.id),
        imagenes=orden_service.listar_imagenes(db, orden.id),
        detalles=detalles,
        lineas_a_cotizar=lineas_a_cotizar,
        total_parcial=lineas_a_cotizar > 0,
        total=sum(
            (d.subtotal for d in detalles if d.subtotal is not None), Decimal("0")
        ),
        pagada=orden.pagada,
        puede_pagar=puede_pagar(orden),
        pago=PagoResponse.model_validate(orden.pagos[-1]) if orden.pagos else None,
        # Uno anulado es un borrador del taller: al cliente no le sirve.
        presupuestos=[p for p in presupuestos_service.listar(db, orden.id) if p.estado != "anulado"],
    )
