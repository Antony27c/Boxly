from typing import List, Optional

from sqlalchemy import BigInteger, and_, cast, delete, exists, func, not_, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.v1.pagos.motivos import cargar_motivos
from app.api.v1.presupuestos import repository as presupuestos_repository
from app.models.detalle_orden import DetalleOrden
from app.models.imagen_orden import ImagenOrden
from app.models.notificacion import Notificacion
from app.models.orden import Historial_estado, Orden
from app.models.pago import Pago
from app.schemas.paginacion import ParametrosPagina, aplicar, contar

# Relaciones que siempre serializa OrdenResponse: las de uno-a-uno con
# joinedload (una sola query) y la colección de pagos con selectinload.
_LOADERS_ORDEN = (
    joinedload(Orden.cliente),
    joinedload(Orden.vehiculo),
    joinedload(Orden.mecanico),
    joinedload(Orden.cobro_propuesto_por),
    joinedload(Orden.cobro_aprobado_por),
    selectinload(Orden.pagos),
    selectinload(Orden.detalles),
)

ESTADOS_CERRADOS = ("entregado", "cancelado")

# Una orden cerrada todavía "vigente": el cobro sigue abierto (pendiente de
# aprobar, o aprobado y sin un pago aprobado). Es lo que miran "por cobrar" del
# Dashboard y los cobros de Hoy aunque el auto ya se haya entregado.
_COBRO_ABIERTO = or_(
    Orden.cobro_estado == "pendiente",
    and_(
        Orden.cobro_estado == "aprobado",
        Orden.costo_final > 0,
        not_(exists().where(Pago.orden_id == Orden.id, Pago.estado == "aprobado")),
    ),
)

# ?alcance= del listado: "vigentes" es lo que usan el tablero, Hoy y el
# Dashboard (abiertas más las cerradas con cobro abierto), y "cerradas" las
# entregadas o canceladas (el tablero pide solo las últimas, paginadas).
ALCANCES = {
    "vigentes": or_(Orden.estado.not_in(ESTADOS_CERRADOS), _COBRO_ABIERTO),
    "cerradas": Orden.estado.in_(ESTADOS_CERRADOS),
}


class OrdenRepository:

    @staticmethod
    def _filtrar(
        estado: Optional[str] = None,
        mecanico_id: Optional[int] = None,
        alcance: Optional[str] = None,
        vehiculo_id: Optional[int] = None,
    ):
        query = select(Orden)
        if estado:
            query = query.where(Orden.estado == estado)
        if mecanico_id is not None:
            query = query.where(Orden.mecanico_id == mecanico_id)
        if vehiculo_id is not None:
            query = query.where(Orden.vehiculo_id == vehiculo_id)
        if alcance:
            query = query.where(ALCANCES[alcance])
        return query

    def obtener_ordenes(
        self,
        db: Session,
        estado: Optional[str] = None,
        mecanico_id: Optional[int] = None,
        *,
        alcance: Optional[str] = None,
        vehiculo_id: Optional[int] = None,
        pagina: Optional[ParametrosPagina] = None,
    ) -> List[Orden]:
        """Órdenes del taller, más nuevas primero (paginadas si llega ``pagina``)."""
        query = (
            self._filtrar(estado, mecanico_id, alcance, vehiculo_id)
            # id como desempate: con limit/offset el orden tiene que ser estable.
            .order_by(Orden.fecha_ingreso.desc(), Orden.id.desc())
            .options(*_LOADERS_ORDEN)
        )
        if pagina is not None:
            query = aplicar(query, pagina)
        ordenes = list(db.scalars(query).all())
        # Una query para los pagos de toda la página (motivo_devolucion).
        cargar_motivos(db, (p for orden in ordenes for p in orden.pagos))
        return ordenes

    def contar_ordenes(
        self,
        db: Session,
        estado: Optional[str] = None,
        mecanico_id: Optional[int] = None,
        *,
        alcance: Optional[str] = None,
        vehiculo_id: Optional[int] = None,
    ) -> int:
        """Total con los mismos filtros, sin paginar (header X-Total-Count)."""
        return contar(db, self._filtrar(estado, mecanico_id, alcance, vehiculo_id))

    def obtener_por_id(self, db: Session, orden_id: int) -> Optional[Orden]:
        orden = db.get(Orden, orden_id, options=_LOADERS_ORDEN)
        if orden is not None:
            cargar_motivos(db, orden.pagos)
        return orden

    def obtener_bloqueada(self, db: Session, orden_id: int) -> Optional[Orden]:
        """La orden con lock de fila (FOR UPDATE; SQLite lo ignora) y datos frescos.

        Todo lo que valida el estado de la orden y después escribe (estado,
        líneas, stock, cobro) pasa por acá: con READ COMMITTED dos requests
        que leen la orden antes de que la otra escriba validan las dos. El
        lock va siempre primero (antes que pagos o repuestos) para que el
        orden de los locks sea el mismo en todos los caminos.

        ``populate_existing`` relee la orden y sus relaciones aunque ya estén
        en la sesión (p. ej. por el pre-check del router); el ``flush`` previo
        evita que esa relectura pise cambios pendientes (``autoflush`` está
        apagado). ``of=Orden``: Postgres no bloquea el lado nullable de los
        outer joins de las relaciones.
        """
        db.flush()
        return db.scalar(
            select(Orden)
            .where(Orden.id == orden_id)
            .options(*_LOADERS_ORDEN)
            .with_for_update(of=Orden)
            .execution_options(populate_existing=True)
        )

    def siguiente_codigo(self, db:Session) -> str:
        """``OT-<n>`` correlativo por taller (el filtro de taller lo pone la sesión).

        Una sola query de máximo sobre los códigos ``OT-`` puramente numéricos
        (los cargados a mano como ``OT-TZ`` no cuentan): ``ltrim`` con los
        dígitos deja vacío solo lo numérico, y funciona igual en SQLite y
        Postgres. Dos altas simultáneas pueden leer el mismo máximo: la segunda
        choca con ``uq_ordenes_taller_codigo`` y ``crear_orden`` reintenta.
        """
        numero = func.substr(Orden.codigo, 4)
        maximo = db.scalar(
            select(func.max(cast(numero, BigInteger))).where(
                Orden.codigo.like("OT-%"),
                func.length(numero).between(1, 18),
                func.ltrim(numero, "0123456789") == "",
            )
        )
        return f"OT-{max(maximo or 0, 1000) + 1}"

    def crear(self, db:Session, orden:Orden) -> Orden:
        db.add(orden)
        db.commit()
        db.refresh(orden)
        return orden

    def guardar_historial(
        self, db: Session, *, orden_id: int, usuario_id: int, estado_anterior: Optional[str],
        estado_nuevo: str, comentario: Optional[str] = None,
    ) -> Historial_estado:

        historial = Historial_estado(
            orden_id=orden_id,
            usuario_id=usuario_id,
            estado_anterior=estado_anterior,
            estado_nuevo=estado_nuevo,
            comentario=comentario,
        )
        db.add(historial)
        
        return historial
    def guardar_notificacion(self, db: Session, **campos) -> Notificacion:
        notificacion = Notificacion(**campos)
        db.add(notificacion)
        db.commit()
        db.refresh(notificacion)
        return notificacion

    def listar_notificaciones(self, db: Session, orden_id: int) -> List[Notificacion]:
        stmt = (
            select(Notificacion)
            .where(Notificacion.orden_id == orden_id)
            .order_by(Notificacion.creado_en.desc(), Notificacion.id.desc())
        )
        return list(db.scalars(stmt).all())

    def obtener_historial(self, db:Session, orden_id:int) -> List[Historial_estado]:
        stmt = (
            select(Historial_estado)
            .where(Historial_estado.orden_id == orden_id)
            .options(selectinload(Historial_estado.usuario))
            .order_by(Historial_estado.fecha, Historial_estado.id)
        )
        return list(db.scalars(stmt).all())
    def guardar_cambios(self, db: Session, orden: Orden) -> Orden:
        db.add(orden)
        db.commit()
        db.refresh(orden)
        cargar_motivos(db, orden.pagos)
        return orden
    def eliminar(self, db:Session, orden: Orden) -> None:
        for historial in db.scalars(
            select(Historial_estado).where(Historial_estado.orden_id == orden.id)
        ):
            db.delete(historial)
        for notificacion in db.scalars(
            select(Notificacion).where(Notificacion.orden_id == orden.id)
        ):
            db.delete(notificacion)
        presupuestos_repository.borrar_de_orden(db, orden.id)
        for imagen in db.scalars(
            select(ImagenOrden).where(ImagenOrden.orden_id == orden.id)
        ):
            db.delete(imagen)
        for detalle in db.scalars(
            select(DetalleOrden).where(DetalleOrden.orden_id == orden.id)
        ):
            db.delete(detalle)
        db.delete(orden)
        db.commit()

    def listar_detalles (self, db: Session, orden_id:int) -> List[DetalleOrden]:
        stmt =(
            select(DetalleOrden)
            .where(DetalleOrden.orden_id == orden_id)
            .options(selectinload(DetalleOrden.repuesto))
            .order_by(DetalleOrden.id)
        )
        return list(db.scalars(stmt).all())
    def obtener_detalle(self, db:Session, orden_id:int, detalle_id:int) -> Optional[DetalleOrden]:
        stmt = select(DetalleOrden).where(
            DetalleOrden.id == detalle_id,
            DetalleOrden.orden_id == orden_id,   
        )
        return db.scalar(stmt)

    def guardar_detalle(self, db: Session, detalle:DetalleOrden) -> DetalleOrden:
        db.add(detalle)
        db.commit()
        db.refresh(detalle)
        return detalle
    def borrar_detalle(self, db: Session, detalle: DetalleOrden) -> bool:
        """Borra la línea sin commitear; False si ya no estaba (otro request la borró)."""
        resultado = db.execute(
            delete(DetalleOrden).where(
                DetalleOrden.id == detalle.id, DetalleOrden.orden_id == detalle.orden_id
            )
        )
        return resultado.rowcount == 1

    def listar_imagenes(self, db:Session, orden_id: int) -> List[ImagenOrden]:
        stmt = (
            select(ImagenOrden)
            .where(ImagenOrden.orden_id == orden_id)
            .order_by(ImagenOrden.fecha, ImagenOrden.id)
        )
        return list(db.scalars(stmt).all())
    def obtener_imagen(self, db:Session, imagen_id:int) -> Optional[ImagenOrden]:
        return db.get(ImagenOrden,imagen_id)
    def guardar_imagen(self, db:Session, imagen:ImagenOrden) -> ImagenOrden:
        db.add(imagen)
        db.commit()
        db.refresh(imagen)
        return imagen
    def eliminar_imagen(self, db: Session, imagen:ImagenOrden) -> None:
        db.delete(imagen)
        db.commit()
orden_repository = OrdenRepository()