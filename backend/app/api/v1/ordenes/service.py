import uuid
from datetime import datetime, timezone
from functools import partial
from typing import List, Optional

import anyio
from fastapi import BackgroundTasks, HTTPException, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.mecanicos.service import validar_mecanico_activo
from app.api.v1.pagos.service import cobra_online, marcar_aprobado, puede_pagar
from app.api.v1.presupuestos import repository as presupuestos_repository
from app.api.v1.repuestos.service import registrar_movimiento_stock
from app.api.v1.telegram.service import programar_aviso_orden
from app.api.v1.users import repository as users_repository
from app.core import imagenes
from app.core.config import UPLOADS_DIR, get_settings
from app.core.email import (
    enviar_notificacion_cambio_estado,
    enviar_notificacion_cobro,
    enviar_presupuesto,
    pesos,
)
from app.core.errores import COBRO_EMITIDO, ORDEN_PAGADA, ErrorConCodigo
from app.core.marca import con_marca
from app.core.security import create_invitation_token
from app.db.session import SessionLocal, fijar_taller
from app.models.detalle_orden import DetalleOrden
from app.models.imagen_orden import ImagenOrden
from app.models.orden import Orden
from app.models.pago import Pago
from app.models.repuesto import Repuesto
from app.models.usuario import RolUsuario, Usuario, es_admin
from app.models.vehiculo import Vehiculo
from app.schemas.detalle_orden import DetalleOrdenCreate, DetalleOrdenResponse, DetallePrecioUpdate
from app.schemas.imagen_orden import ImagenOrdenResponse
from app.schemas.orden import (
    ESTADOS_ORDEN,
    EstadoOrdenResponse,
    HistorialResponse,
    NotificacionResponse,
    OrdenCreate,
    OrdenUpdate,
    PagoLocalRequest,
)
from app.schemas.paginacion import ParametrosPagina

from .repository import orden_repository

MAX_BYTES_IMAGEN = 5 * 1024 * 1024

# Órdenes de la request que van "sin dinero" (llamador mecánico). Se guarda en
# session.info —como el taller de fijar_taller— porque un atributo suelto en la
# instancia ORM se pierde si la sesión la vuelve a cargar (p. ej. db.get con
# loader options en el segundo llamado del mismo request).
_CLAVE_SIN_DINERO = "ordenes_sin_dinero"


def _marcar_sin_dinero(db: Session, orden_id: int) -> None:
    db.info.setdefault(_CLAVE_SIN_DINERO, set()).add(orden_id)


def _es_sin_dinero(db: Session, orden_id: int) -> bool:
    return orden_id in db.info.get(_CLAVE_SIN_DINERO, ())


def _extension_imagen(contenido: bytes) -> Optional[str]:
    if contenido.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        return ".webp"
    return None


def _borrar_archivo(url: str) -> None:
    ruta = (UPLOADS_DIR / url.removeprefix("/uploads/")).resolve()
    if ruta.is_relative_to(UPLOADS_DIR.resolve()):
        ruta.unlink(missing_ok=True)

TRANSICIONES_VALIDAS = {
    "pendiente":["ingresado","cancelado"],
    "ingresado": ["en_diagnostico", "cancelado"],
    "en_diagnostico": ["esperando_repuestos", "listo", "cancelado"],
    "esperando_repuestos": ["listo", "cancelado"],
    "listo": ["entregado"],
    "entregado": [],
    "cancelado": []
}

ESTADOS_COBRABLES = ("listo", "entregado")


class OrdenService:

    def _validar_cobrable(self, orden: Orden) -> None:
        if orden.estado not in ESTADOS_COBRABLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El cobro se emite cuando la orden está lista o entregada",
            )
        if orden.pagada:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La orden ya está pagada")

    def _orden_bloqueada(self, db: Session, orden_id: int) -> Orden:
        """La orden con lock y datos frescos (ver OrdenRepository.obtener_bloqueada)."""
        orden = orden_repository.obtener_bloqueada(db, orden_id)
        if orden is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orden no encontrada")
        return orden

    def _aprobar_cobro(self, orden: Orden, monto, usuario_id: int) -> None:
        # Sin propuesta previa (el flujo actual) quien emite el cobro es también
        # quien fija el monto; una propuesta vieja ('pendiente') se conserva
        # para saber qué se había propuesto y quién.
        if orden.cobro_estado != "pendiente":
            orden.monto_propuesto = monto
            orden.cobro_propuesto_por_id = usuario_id
        orden.costo_final = monto
        orden.cobro_estado = "aprobado"
        orden.cobro_aprobado_por_id = usuario_id
        orden.cobro_aprobado_en = datetime.now(timezone.utc)

    def _fijar_cobro(self, orden: Orden, monto, usuario_id: int) -> bool:
        """Única vía para emitir o aprobar el cobro: POST /cobro, POST
        /cobro/aprobar y PATCH costo_final validan lo mismo.

        La orden tiene que venir de `_orden_bloqueada`: con el lock, un
        agregar_detalle o un pago en paralelo no pueden colarse entre la
        validación y la escritura. Devuelve False si el cobro ya estaba
        emitido por ese mismo monto (doble clic): no cambia nada ni se
        vuelve a avisar al cliente.
        """
        self._validar_cobrable(orden)
        # Reemitir pisaría el monto de un link de pago que el cliente ya
        # puede tener: primero se anula (eso rechaza los pagos pendientes).
        if orden.cobro_estado == "aprobado":
            if monto is not None and monto == orden.costo_final:
                return False
            raise ErrorConCodigo(
                status_code=status.HTTP_409_CONFLICT,
                detail="El cobro ya está emitido; anulalo para emitir otro",
                codigo=COBRO_EMITIDO,
            )
        if any(pago.estado in ("pendiente", "aprobado") for pago in orden.pagos):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La orden tiene un pago pendiente o aprobado; no se puede cambiar el costo final",
            )
        if any(d.precio_unitario is None for d in orden.detalles):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Hay trabajos sin cotizar")
        if presupuestos_repository.abierto(Session.object_session(orden), orden.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Hay un presupuesto esperando respuesta. Anotá lo que contestó el cliente o anulalo.",
            )
        if monto is None or monto <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Indicá el monto a cobrar",
            )
        self._aprobar_cobro(orden, monto, usuario_id)
        return True

    def _avisar_cobro(self, orden: Orden, background_tasks: BackgroundTasks | None) -> None:
        # Telegram va antes: si la tarea del correo falla, corta las siguientes.
        programar_aviso_orden(background_tasks, orden.id, tipo="cobro")
        if background_tasks is None or not orden.cliente or not orden.cliente.email:
            return
        background_tasks.add_task(self.enviar_y_registrar_aviso, orden.id, "", None, "cobro")

    def emitir_cobro(
        self, db: Session, orden_id: int, monto, usuario: Usuario,
        background_tasks: BackgroundTasks | None = None,
    ) -> Orden:
        if usuario.rol == RolUsuario.mecanico:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El mecánico no emite cobros")
        orden = self._orden_bloqueada(db, orden_id)
        emitido = self._fijar_cobro(orden, monto, usuario.id)
        orden = orden_repository.guardar_cambios(db, orden)
        if emitido:
            self._avisar_cobro(orden, background_tasks)
        return orden

    def aprobar_cobro(
        self, db: Session, orden_id: int, monto, usuario_id: int,
        background_tasks: BackgroundTasks | None = None,
    ) -> Orden:
        """Aprueba un cobro propuesto (órdenes viejas en 'pendiente') o lo emite
        con el monto indicado; mismas reglas que emitir_cobro."""
        orden = self._orden_bloqueada(db, orden_id)
        emitido = self._fijar_cobro(orden, monto or orden.monto_propuesto, usuario_id)
        orden = orden_repository.guardar_cambios(db, orden)
        if emitido:
            self._avisar_cobro(orden, background_tasks)
        return orden

    def anular_cobro(self, db: Session, orden_id: int, usuario: Usuario) -> Orden:
        """Anula el cobro emitido para poder volver a tocar las líneas (F4b).

        Limpia el monto y el estado del cobro, y deja los pagos online
        pendientes como rechazados: si el cliente ya tenía el link de Mercado
        Pago, el webhook que llegue aprobado queda 'duplicado' para devolución
        manual en vez de pagar una orden sin cobro vigente.
        """
        # Mismo lock que registrar_pago_local: serializa con el webhook de MP,
        # que también bloquea la orden antes de aprobar un pago.
        orden = self._orden_bloqueada(db, orden_id)
        if orden.pagada:
            raise ErrorConCodigo(
                status_code=status.HTTP_409_CONFLICT,
                detail="La orden ya está pagada",
                codigo=ORDEN_PAGADA,
            )
        if orden.cobro_estado != "aprobado" or orden.costo_final is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La orden no tiene un cobro emitido para anular",
            )
        orden.costo_final = None
        orden.cobro_estado = None
        orden.cobro_aprobado_por_id = None
        orden.cobro_aprobado_en = None
        orden.monto_propuesto = None
        orden.cobro_propuesto_por_id = None
        for pago in orden.pagos:
            if pago.estado == "pendiente":
                pago.estado = "rechazado"
        orden_repository.guardar_historial(
            db,
            orden_id=orden.id,
            usuario_id=usuario.id,
            estado_anterior=orden.estado,
            estado_nuevo=orden.estado,
            comentario=f"Cobro anulado por {usuario.apellido}, {usuario.nombre}",
        )
        return orden_repository.guardar_cambios(db, orden)

    def registrar_pago_local(self, db: Session, orden_id: int, datos: PagoLocalRequest) -> Orden:
        """Pago presencial (efectivo, tarjeta, transferencia u otro) de un cobro emitido.

        Queda como un `Pago` aprobado más: la orden pasa a pagada por el mismo
        camino que un pago online aprobado y las métricas lo cuentan igual.
        """
        # Lock de la orden: dos registros simultáneos no pueden pagarla dos veces.
        orden = self._orden_bloqueada(db, orden_id)
        if orden.pagada:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La orden ya está pagada")
        if orden.cobro_estado != "aprobado" or orden.costo_final is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La orden no tiene un cobro emitido para registrar el pago",
            )
        # Sin pagos parciales por ahora: se registra el cobro completo.
        if datos.monto != orden.costo_final:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"El monto tiene que ser el del cobro emitido: $ {orden.costo_final:,.2f}",
            )
        # Un intento de pago online que quedó abierto no puede cobrarse después.
        for pendiente in orden.pagos:
            if pendiente.estado == "pendiente":
                pendiente.estado = "rechazado"
        referencia = (datos.referencia or "").strip() or None
        pago = Pago(
            orden_id=orden.id, monto=orden.costo_final, estado="pendiente",
            medio=datos.medio, referencia=referencia,
        )
        db.add(pago)
        db.flush()
        marcar_aprobado(pago)
        db.commit()
        db.expire(orden)
        return self.obtener_detalle_orden(db, orden_id)

    def listar_estados(self) -> List[EstadoOrdenResponse]:
        return [
            EstadoOrdenResponse(
                codigo=codigo,
                nombre=nombre,
                descripcion=descripcion,
                siguientes=TRANSICIONES_VALIDAS.get(codigo, []),
            )
            for codigo, (nombre, descripcion) in ESTADOS_ORDEN.items()
        ]
    
    def obtener_lista_ordenes(
        self,
        db: Session,
        estado: Optional[str] = None,
        mecanico_id: Optional[int] = None,
        *,
        alcance: Optional[str] = None,
        vehiculo_id: Optional[int] = None,
        pagina: Optional[ParametrosPagina] = None,
    ) -> tuple[List[Orden], int]:
        """La página pedida y el total con los mismos filtros."""
        filtros = {"alcance": alcance, "vehiculo_id": vehiculo_id}
        ordenes = orden_repository.obtener_ordenes(db, estado, mecanico_id, pagina=pagina, **filtros)
        # `sin_dinero` (precios, montos, cobro y pagos) solo se oculta cuando el
        # llamador es el mecánico (mecanico_id propio).
        for orden in ordenes:
            orden.sin_dinero = mecanico_id is not None
        if pagina is None or (pagina.limit is None and not pagina.offset):
            return ordenes, len(ordenes)
        return ordenes, orden_repository.contar_ordenes(db, estado, mecanico_id, **filtros)

    def obtener_detalle_orden(self, db: Session, orden_id: int, mecanico_id: Optional[int] = None) -> Orden:
        orden = orden_repository.obtener_por_id(db, orden_id)
        if not orden or (mecanico_id is not None and orden.mecanico_id != mecanico_id):

            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Orden no encontrada")
        # `sin_dinero` es pegajoso dentro del request: el router valida el acceso
        # con filtro_mecanico y después llama a los sub-recursos (detalles,
        # historial) en la misma sesión. La marca va en session.info porque un
        # atributo suelto del ORM se pierde si la instancia se recarga.
        if mecanico_id is not None:
            orden.sin_dinero = True
            _marcar_sin_dinero(db, orden_id)
        return orden

    def validar_edicion_mecanico(
        self, db: Session, orden_id: int, datos: OrdenUpdate, mecanico_id: Optional[int]
    ) -> None:
        if mecanico_id is None:
            return
        self.obtener_detalle_orden(db, orden_id, mecanico_id)
        if datos.mecanico_id is not None and datos.mecanico_id != mecanico_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="No podés reasignar la orden a otro mecánico",
            )
        # El mecánico tampoco escribe dinero: el presupuesto estimado y el
        # monto final los fija administración o recepción.
        if datos.costo_estimado is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="El presupuesto estimado lo fija administración o recepción",
            )
        if datos.costo_final is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="El monto final a cobrar lo fija administración o recepción",
            )

    def crear_orden(self, db:Session, datos:OrdenCreate, creado_por_id:int)-> Orden:
        vehiculo = db.get(Vehiculo, datos.vehiculo_id)
        if vehiculo is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail= "vehiculo no encontrado")
        if datos.mecanico_id is not None:
            validar_mecanico_activo(db, datos.mecanico_id)

        cliente_id = vehiculo.cliente_id
        vehiculo_id = vehiculo.id
        for intento in range(3):
            orden = Orden(
                cliente_id = cliente_id,
                vehiculo_id=vehiculo_id,
                creado_por_id=creado_por_id,
                mecanico_id=datos.mecanico_id,
                codigo=orden_repository.siguiente_codigo(db),
                estado="pendiente",
                descripcion_ingreso=datos.descripcion_ingreso,
                costo_estimado=datos.costo_estimado,
                fecha_estimada_entrega= datos.fecha_estimada_entrega,
            )
            db.add(orden)
            try:
                db.flush()
                orden_repository.guardar_historial(
                    db,
                    orden_id=orden.id,
                    usuario_id=creado_por_id,
                    estado_anterior= None,
                    estado_nuevo="pendiente",
                    comentario="Orden creada",
                )
                orden = orden_repository.guardar_cambios(db, orden)
                return orden
            except IntegrityError as exc:
                db.rollback()
                if intento == 2 or "codigo" not in str(exc).lower():
                    raise

    def editar_orden(
        self, db: Session, orden_id: int, datos: OrdenUpdate, usuario_id: int,
        background_tasks: BackgroundTasks | None = None,
    ) -> Orden:
        # Lock primero: dos "Cancelar" a la vez no pueden ver las dos la orden
        # abierta y devolver el stock dos veces.
        orden = self._orden_bloqueada(db, orden_id)
        # El PATCH también lo puede hacer el mecánico: la exposición de dinero
        # va por rol (administración y recepción sí ven precios y montos).
        orden.sin_dinero = db.get(Usuario, usuario_id).rol == RolUsuario.mecanico

        if orden.estado in ("entregado", "cancelado"):
            # La orden está cerrada: no admite cambios de datos. La única
            # excepción es dejar un comentario en el historial (re-enviar el
            # mismo estado no cuenta como cambio).
            campos = datos.model_dump(exclude={"comentario_cambio"}, exclude_unset=True)
            if campos.get("estado") == orden.estado:
                campos.pop("estado")
            comentario = (datos.comentario_cambio or "").strip()
            if campos or not comentario:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Orden cerrada: no se puede modificar",
                )
            orden_repository.guardar_historial(
                db,
                orden_id=orden.id,
                usuario_id=usuario_id,
                estado_anterior=orden.estado,
                estado_nuevo=orden.estado,
                comentario=comentario,
            )
            return orden_repository.guardar_cambios(db, orden)

        notificar_estado = None

        cobro_emitido = datos.costo_final is not None and self._fijar_cobro(
            orden, datos.costo_final, usuario_id
        )
        if datos.mecanico_id is not None:
            validar_mecanico_activo(db, datos.mecanico_id)
       
        if datos.estado and datos.estado != orden.estado:
            if datos.estado not in ESTADOS_ORDEN:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, 
                    detail=f"Estado desconocido: '{datos.estado}'"
                )
            estados_permitidos = TRANSICIONES_VALIDAS.get(orden.estado, [])

            if datos.estado not in estados_permitidos:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Transicion invalida. No se puede pasar de '{orden.estado}' a '{datos.estado}'",
                )

            if not datos.comentario_cambio or not datos.comentario_cambio.strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail= "El comentario es obligatorio al cambiar de estado",
                )
            orden_repository.guardar_historial(
                db, 
                orden_id=orden.id, 
                usuario_id=usuario_id,
                estado_anterior=orden.estado, 
                estado_nuevo=datos.estado,
                comentario=datos.comentario_cambio.strip()

            )
            orden.estado = datos.estado
            if datos.estado == "entregado" and orden.fecha_entrega is None:
                orden.fecha_entrega= datetime.now(timezone.utc)
            if datos.estado in ("entregado", "cancelado"):
                abierto = presupuestos_repository.abierto(db, orden.id)
                if abierto is not None:
                    abierto.estado = "anulado"
            if datos.estado == "cancelado" and self._devolver_stock(db, orden):
                orden_repository.guardar_historial(
                    db,
                    orden_id=orden.id,
                    usuario_id=usuario_id,
                    estado_anterior=orden.estado,
                    estado_nuevo=orden.estado,
                    comentario="Stock devuelto por cancelación",
                )

            notificar_estado = datos.estado
        for campo in (
            "mecanico_id",
            "descripcion_ingreso",
            "diagnostico",
            "costo_estimado",
            "fecha_estimada_entrega",
            "fecha_entrega",
        ):
            valor= getattr(datos, campo)
            if valor is not None:
                setattr(orden, campo, valor)
        orden = orden_repository.guardar_cambios(db, orden)
        if cobro_emitido:
            self._avisar_cobro(orden, background_tasks)
        if notificar_estado:
            programar_aviso_orden(background_tasks, orden.id, datos.comentario_cambio.strip())
        if notificar_estado and background_tasks is not None and orden.cliente and orden.cliente.email:
            background_tasks.add_task(
                self.enviar_y_registrar_aviso, orden.id, datos.comentario_cambio.strip(), None
            )
        return orden

    def enviar_y_registrar_aviso(
        self, orden_id: int, comentario: str, enviado_por_id: Optional[int], tipo: str = "cambio_estado"
    ) -> NotificacionResponse:
        """Manda el aviso (de estado o de cobro) y deja el comprobante en la base.

        Abre su propia sesión: corre en segundo plano, cuando la del request ya se cerró.
        """
        with SessionLocal() as db:
            orden = self.obtener_detalle_orden(db, orden_id)
            # La sesión de fondo arranca sin taller: se fija el de la orden
            # para que el comprobante quede en el taller que la generó.
            fijar_taller(db, orden.taller_id)
            vehiculo = orden.vehiculo
            datos_comunes = (
                orden.cliente.email,
                orden.cliente.nombre,
                vehiculo.patente if vehiculo else "N/A",
                vehiculo.marca if vehiculo else "N/A",
                vehiculo.modelo if vehiculo else "N/A",
                orden.codigo,
                ESTADOS_ORDEN[orden.estado][0],
            )
            # El cliente paga online desde su portal; sin cobro online el correo
            # indica pagar en el local.
            enlace_pago = (
                f"{get_settings().frontend_url.rstrip('/')}/portal/orden/{orden.id}"
                if cobra_online(orden.taller_id)
                else ""
            )
            marca = con_marca(db, orden.taller_id)
            if tipo == "cobro":
                envio = anyio.from_thread.run(
                    partial(enviar_notificacion_cobro, **marca),
                    *datos_comunes, pesos(orden.costo_final), enlace_pago,
                )
            elif tipo in ("presupuesto", "recordatorio_presupuesto"):
                # Pudo anularse o responderse antes de que saliera: va el último.
                items = presupuestos_repository.listar(db, orden.id)[0].items
                envio = anyio.from_thread.run(
                    partial(enviar_presupuesto, **marca),
                    *datos_comunes[:-1],
                    [(f"{i.cantidad} x {i.descripcion}", pesos(i.subtotal)) for i in items],
                    pesos(sum(i.subtotal for i in items)),
                    self._enlace_portal(db, orden),
                    tipo == "recordatorio_presupuesto",
                )
            else:
                envio = anyio.from_thread.run(
                    partial(enviar_notificacion_cambio_estado, **marca),
                    *datos_comunes,
                    comentario,
                    orden.estado,
                    pesos(orden.costo_final) if puede_pagar(orden) else None,
                    orden.pagada,
                    enlace_pago,
                )
            notificacion = orden_repository.guardar_notificacion(
                db,
                orden_id=orden.id,
                tipo=tipo,
                estado_orden=orden.estado,
                destinatario=orden.cliente.email,
                asunto=envio.asunto,
                resultado=envio.resultado,
                error=envio.error,
                enviado_por_id=enviado_por_id,
            )
            return NotificacionResponse.model_validate(notificacion)

    def _enlace_portal(self, db: Session, orden: Orden) -> str:
        """La orden en el portal. Si el cliente no tiene cuenta, primero la activa y llega igual."""
        base, ruta = get_settings().frontend_url.rstrip("/"), f"/portal/orden/{orden.id}"
        cliente = orden.cliente
        if users_repository.get_by_cliente_id(db, cliente.id) or users_repository.get_by_email(
            db, cliente.email
        ):
            return base + ruta
        return f"{base}/activar#token={create_invitation_token(cliente.id, cliente.email)}&ir={ruta}"

    def reenviar_aviso(self, db: Session, orden_id: int, usuario_id: int) -> NotificacionResponse:
        orden = self.obtener_detalle_orden(db, orden_id)
        if not orden.cliente or not orden.cliente.email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="El cliente no tiene un email cargado",
            )
        historial = orden_repository.obtener_historial(db, orden_id)
        comentario = (historial[-1].comentario if historial else None) or "Aviso reenviado por el taller"
        return self.enviar_y_registrar_aviso(orden_id, comentario, usuario_id)

    def listar_notificaciones(self, db: Session, orden_id: int) -> List[NotificacionResponse]:
        self.obtener_detalle_orden(db, orden_id)
        return [
            NotificacionResponse.model_validate(item)
            for item in orden_repository.listar_notificaciones(db, orden_id)
        ]

    def obtener_historial_orden(self, db:Session, orden_id: int) -> List[HistorialResponse]:
        self.obtener_detalle_orden(db, orden_id)
        # Los comentarios pueden traer montos ("a $X"): si el llamador es el
        # mecánico (lo marcó el pre-check del router en session.info) se
        # enmascaran; el texto en sí sigue visible.
        sin_dinero = _es_sin_dinero(db, orden_id)
        respuesta = []
        for item in orden_repository.obtener_historial(db,orden_id):
            fila = HistorialResponse.model_validate(item)
            fila.sin_dinero = sin_dinero
            if item.usuario:
                fila.usuario_nombre = f"{item.usuario.apellido}, {item.usuario.nombre}"
            respuesta.append(fila)
        return respuesta

    def eliminar_orden(self, db:Session, orden_id:int) -> Orden:
        orden = self._orden_bloqueada(db, orden_id)
        if orden.estado != "pendiente":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solo se pueden eliminar órdenes pendientes. Para las demás, pasala a 'cancelado'.",
            )
        urls = [imagen.url for imagen in orden.imagenes]
        self._devolver_stock(db, orden)
        orden_repository.eliminar(db, orden)
        for url in urls:
            _borrar_archivo(url)
        return orden

    def _validar_orden_editable(self, orden: Orden) -> None:
        # Una orden pagada no cambia sus líneas: el total ya se cobró (F4).
        # Va primero para que el código estable llegue aunque la orden
        # también esté entregada o cancelada.
        if orden.pagada:
            raise ErrorConCodigo(
                status_code=status.HTTP_409_CONFLICT,
                detail="La orden ya está pagada; no se pueden cambiar sus líneas",
                codigo=ORDEN_PAGADA,
            )
        if orden.estado in ("entregado", "cancelado"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se puede modificar lineas de una orden cerrada",
            )
        # F4b: con el cobro emitido las líneas quedan congeladas hasta anularlo;
        # si no, el cliente pagaría un monto que ya no coincide con las líneas.
        if orden.cobro_estado == "aprobado":
            raise ErrorConCodigo(
                status_code=status.HTTP_409_CONFLICT,
                detail="El cobro ya está emitido; anulalo para cambiar las líneas",
                codigo=COBRO_EMITIDO,
            )

    def _linea_en_presupuesto(self) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este trabajo está en un presupuesto que espera respuesta. Anulalo para cambiarlo.",
        )

    def _devolver_stock(self, db: Session, orden: Orden) -> bool:
        """Devuelve al stock los repuestos de las líneas de la orden.

        Cada reposición es un UPDATE atómico para no pisar movimientos
        concurrentes. Devuelve True si la orden tenía repuestos.
        """
        cantidades: dict[int, int] = {}
        for detalle in orden.detalles:
            if detalle.repuesto_id is not None:
                cantidades[detalle.repuesto_id] = (
                    cantidades.get(detalle.repuesto_id, 0) + detalle.cantidad
                )
        for repuesto_id, cantidad in cantidades.items():
            repuesto = db.get(Repuesto, repuesto_id)
            if repuesto is not None:
                registrar_movimiento_stock(db, repuesto, cantidad)
        return bool(cantidades)

    def _a_response_detalle(
        self, detalle: DetalleOrden, sin_dinero: bool = False
    ) -> DetalleOrdenResponse:
        item = DetalleOrdenResponse.model_validate(detalle)
        item.sin_dinero = sin_dinero
        item.a_cotizar = detalle.precio_unitario is None
        item.subtotal = (
            detalle.cantidad * detalle.precio_unitario
            if detalle.precio_unitario is not None
            else None
        )
        if detalle.repuesto:
            item.repuesto_nombre = detalle.repuesto.nombre
        return item

    def listar_detalles(self, db:Session, orden_id:int) -> List[DetalleOrdenResponse]:
        self.obtener_detalle_orden(db, orden_id)
        # `sin_dinero` lo marcó el pre-check del router en session.info.
        sin_dinero = _es_sin_dinero(db, orden_id)
        lineas = [
            self._a_response_detalle(d, sin_dinero=sin_dinero)
            for d in orden_repository.listar_detalles(db, orden_id)
        ]
        esperando = presupuestos_repository.lineas_esperando(db, orden_id)
        aceptadas = presupuestos_repository.lineas_aceptadas(db, orden_id)
        for linea in lineas:
            if linea.id in esperando:
                linea.presupuesto = "esperando"
            elif linea.id in aceptadas:
                linea.presupuesto = "aceptado"
        return lineas
    def agregar_detalle(
        self, db: Session, orden_id: int, datos: DetalleOrdenCreate,
        usuario: Usuario,
    ) -> DetalleOrdenResponse:
        orden = self._orden_bloqueada(db, orden_id)
        self._validar_orden_editable(orden)
        es_mecanico = usuario.rol == RolUsuario.mecanico
        if es_mecanico and datos.precio_unitario is not None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="El mecánico no carga precios")

        repuesto= None
        if datos.repuesto_id is not None:
            repuesto = db.get(Repuesto, datos.repuesto_id)
            if repuesto is None or not repuesto.activo:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Repuesto no encontrado o inactivo",
                )
        descripcion = datos.descripcion or (repuesto.nombre if repuesto else None)
        if not descripcion:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Las lineas de mano de obra necesitan descripcion",
            )
        precio = datos.precio_unitario
        if precio is None and repuesto is not None:
            precio = repuesto.precio
        # La mano de obra del mecánico queda sin precio ("a cotizar"); recepción
        # y administración la siguen cargando con precio obligatorio.
        if precio is None and not (es_mecanico and repuesto is None):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="las lineas de mano de obra necesitan precio unitario",
            )
        if repuesto is not None and not registrar_movimiento_stock(
            db, repuesto, -datos.cantidad
        ):
            db.refresh(repuesto)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Stock insuficiente: quedan {repuesto.stock} de {repuesto.nombre}",
            )
        detalle = DetalleOrden(
            orden_id=orden.id,
            repuesto_id=datos.repuesto_id,
            descripcion= descripcion,
            cantidad= datos.cantidad,
            precio_unitario=precio,
        )
        orden_repository.guardar_historial(
            db,
            orden_id=orden.id,
            usuario_id= usuario.id,
            estado_anterior=orden.estado,
            estado_nuevo=orden.estado,
            comentario=f"Linea agregada:{datos.cantidad} x {descripcion}",
        )
        return self._a_response_detalle(
            orden_repository.guardar_detalle(db, detalle), sin_dinero=es_mecanico
        )

    def cotizar_detalle(
        self, db: Session, orden_id: int, detalle_id: int,
        datos: DetallePrecioUpdate, usuario_id: int,
    ) -> DetalleOrdenResponse:
        """Cotiza o corrige el precio de una línea (administración y recepción)."""
        orden = self._orden_bloqueada(db, orden_id)
        self._validar_orden_editable(orden)
        detalle = orden_repository.obtener_detalle(db, orden_id, detalle_id)
        if detalle is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Linea no encontrada en esta Orden",
            )
        if detalle_id in presupuestos_repository.lineas_esperando(db, orden_id):
            raise self._linea_en_presupuesto()
        if detalle_id in presupuestos_repository.lineas_aceptadas(db, orden_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El cliente ya aceptó este precio. Quitá el trabajo y mandá otro presupuesto.",
            )
        detalle.precio_unitario = datos.precio_unitario
        orden_repository.guardar_historial(
            db,
            orden_id=orden.id,
            usuario_id=usuario_id,
            estado_anterior=orden.estado,
            estado_nuevo=orden.estado,
            comentario=(
                f"Linea cotizada: {detalle.cantidad} x {detalle.descripcion} "
                f"a ${datos.precio_unitario}"
            ),
        )
        return self._a_response_detalle(orden_repository.guardar_detalle(db, detalle))

    def quitar_detalle( self, db:Session, orden_id: int, detalle_id:int, usuario_id:int) -> None:
        orden = self._orden_bloqueada(db, orden_id)
        self._validar_orden_editable(orden)

        detalle = orden_repository.obtener_detalle(db, orden_id, detalle_id)
        if detalle is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Linea no encontrada en esta Orden",
            )
        if detalle_id in presupuestos_repository.lineas_esperando(db, orden_id):
            raise self._linea_en_presupuesto()
        presupuestos_repository.soltar_linea(db, detalle_id)
        # El stock vuelve solo si este request borró la línea: un DELETE que
        # llega tarde (doble clic) borra 0 filas y no devuelve nada.
        if not orden_repository.borrar_detalle(db, detalle):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Linea no encontrada en esta Orden",
            )
        if detalle.repuesto_id is not None:
            repuesto = db.get(Repuesto, detalle.repuesto_id)
            if repuesto is not None:
                registrar_movimiento_stock(db, repuesto, detalle.cantidad)
        orden_repository.guardar_historial(
            db,
            orden_id=orden.id,
            usuario_id=usuario_id,
            estado_anterior=orden.estado,
            estado_nuevo=orden.estado,
            comentario=f"Linea quitada: {detalle.cantidad} x {detalle.descripcion}",
        )
        db.commit()
    def listar_imagenes(self, db:Session, orden_id: int) -> List[ImagenOrdenResponse]:
        self.obtener_detalle_orden(db, orden_id)
        return [
            ImagenOrdenResponse.model_validate(img)
            for img in orden_repository.listar_imagenes(db, orden_id)
        ]
    def agregar_imagen(
        self, db: Session, orden_id: int, archivo: UploadFile, etapa: Optional[str], usuario_id: int,
        detalle_id: Optional[int] = None,
    ) -> ImagenOrdenResponse:
        orden = self.obtener_detalle_orden(db, orden_id)
        etapa = etapa or orden.estado
        if etapa not in ESTADOS_ORDEN:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Etapa desconocida: '{etapa}'",
            )

        if detalle_id is not None and orden_repository.obtener_detalle(db, orden_id, detalle_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Linea no encontrada en esta Orden",
            )

        contenido = archivo.file.read(MAX_BYTES_IMAGEN + 1)
        contenido, extension = imagenes.procesar(contenido)

        nombre_archivo = f"{uuid.uuid4().hex}{extension}"
        imagen = ImagenOrden(
            orden_id=orden.id,
            etapa=etapa,
            url=f"/uploads/ordenes/{orden.id}/{nombre_archivo}",
            usuario_id=usuario_id,
            detalle_id=detalle_id,
        )
        imagen = orden_repository.guardar_imagen(db, imagen)

        # El archivo se escribe después del commit: si falla, se borra la
        # fila para no quedar con una imagen registrada sin archivo.
        try:
            imagenes.guardar(
                contenido,
                UPLOADS_DIR / "ordenes" / str(orden.id) / nombre_archivo,
            )
        except Exception:
            orden_repository.eliminar_imagen(db, imagen)
            raise
        return ImagenOrdenResponse.model_validate(imagen)
    def eliminar_imagen(self, db:Session, orden_id:int, imagen_id: int, usuario: Usuario)-> None:
        self.obtener_detalle_orden(db, orden_id)
        imagen= orden_repository.obtener_imagen(db, imagen_id)
        if imagen is None or imagen.orden_id != orden_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imagen no encontrada")
        if not es_admin(usuario) and imagen.usuario_id != usuario.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo el administrador o quien subió la foto puede borrarla",
            )
        _borrar_archivo(imagen.url)
        orden_repository.eliminar_imagen(db, imagen)
orden_service = OrdenService()