import { api, tieneCodigo, urlArchivo } from '@/lib/api'
import { diaServidor, formatearFechaHora } from '@/lib/fechas'
import { formatearMontoAR, parsearMontoAR } from '@/lib/montos'

const RECURSO = '/api/v1/ordenes'

const CODIGOS = {
  Pendiente: 'pendiente',
  Ingresado: 'ingresado',
  'En diagnóstico': 'en_diagnostico',
  'Esperando repuestos': 'esperando_repuestos',
  Listo: 'listo',
  Entregado: 'entregado',
  Cancelado: 'cancelado',
}

export const ESTADOS_ORDEN = Object.keys(CODIGOS)

/* Monto que manda el servidor → número exacto, o null si no es un monto.
   Los Decimal llegan como texto con punto decimal ("185000.50") o como
   número; el formato argentino ("185.000,50") es solo para mostrar y acá
   se rechaza, para no confundir puntos de miles con decimales. */
export function montoDelServidor(valor) {
  if (typeof valor === 'number') return Number.isFinite(valor) ? valor : null
  const texto = String(valor ?? '').trim()
  return /^\d+(\.\d+)?$/.test(texto) ? Number(texto) : null
}

const TRANSICIONES = {
  Pendiente: ['Ingresado', 'Cancelado'],
  Ingresado: ['En diagnóstico', 'Cancelado'],
  'En diagnóstico': ['Esperando repuestos', 'Listo', 'Cancelado'],
  'Esperando repuestos': ['Listo', 'Cancelado'],
  Listo: ['Entregado'],
  Entregado: [],
  Cancelado: [],
}

export const DESCRIPCION_ESTADOS = {
  Pendiente: 'La orden está abierta pero el vehículo todavía no entró al taller.',
  Ingresado: 'El vehículo ya está en el taller y espera que lo revise un mecánico.',
  'En diagnóstico': 'El mecánico está revisando el vehículo para encontrar la falla y armar el presupuesto.',
  'Esperando repuestos': 'El trabajo está frenado hasta que lleguen los repuestos pedidos.',
  Listo: 'El trabajo terminó y el vehículo está listo para que lo retiren.',
  Entregado: 'El cliente retiró el vehículo. La orden queda cerrada.',
  Cancelado: 'La orden se canceló y no se va a hacer el trabajo.',
}

export const ESTADOS_COBRABLES = ['Listo', 'Entregado']

// 'pendiente' ya no se genera: el mecánico no propone cobros ni ve montos
// (S3 y MC1). Se deja solo para administración y recepción, porque puede haber
// órdenes viejas con cobro_estado 'pendiente' y monto_propuesto que todavía se
// aprueban con POST /ordenes/{id}/cobro/aprobar. Borrar esta rama (y la de
// "Revisar/Aprobar cobro" en accionPrincipal, TarjetaOrden, CobroOrden y el filtro
// "Cobro pendiente") recién cuando una migración resuelva esas órdenes.
export function estadoCobro(orden) {
  if (orden.pagada) return 'pagada'
  if (orden.cobro_estado === 'aprobado' && Number(orden.costo_final) > 0) return 'aprobado'
  if (orden.cobro_estado === 'pendiente') return 'pendiente'
  return ESTADOS_COBRABLES.includes(orden.estado) ? 'sin_cobro' : null
}

export function proximosEstados(estado) {
  return TRANSICIONES[estado] ?? []
}

export const MOTIVO_A_COTIZAR = 'Cotizá los trabajos pendientes antes de cobrar.'

/* Con el cobro emitido las líneas no se tocan: el backend responde 409 con
   este código (se reconoce por el código, nunca por el texto) y hay que
   anular el cobro antes de cambiarlas. */
export const CODIGO_COBRO_EMITIDO = 'cobro_emitido'
export const AVISO_COBRO_EMITIDO = 'El cobro ya está emitido: anulalo para cambiar las líneas.'

/* ¿La orden tiene un cobro emitido y sin pagar? Mira solo cobro_estado, que
   llega aunque falte el monto (el mecánico no recibe costo_final, MC1). */
export function cobroEmitido(orden) {
  return orden?.cobro_estado === 'aprobado' && !orden.pagada
}

// Medios del pago registrado en el local (POST /ordenes/{id}/pago-local).
export const MEDIOS_PAGO_LOCAL = [
  { valor: 'efectivo', texto: 'Efectivo' },
  { valor: 'tarjeta', texto: 'Tarjeta' },
  { valor: 'transferencia', texto: 'Transferencia' },
  { valor: 'otro', texto: 'Otro' },
]

/* "Pagada en el taller (efectivo)" o "Pagada online (Mercado Pago)" según el
   medio del pago aprobado; sin medio conocido, solo "Pagada". */
export function textoPagada(medio) {
  if (medio === 'mercadopago') return 'Pagada online (Mercado Pago)'
  const local = MEDIOS_PAGO_LOCAL.find((opcion) => opcion.valor === medio)
  return local ? `Pagada en el taller (${local.texto.toLowerCase()})` : 'Pagada'
}

/* El 409 del backend al reemitir un cobro ya emitido trae el mismo código. */
export function esCobroYaEmitido(problema) {
  return tieneCodigo(problema, CODIGO_COBRO_EMITIDO)
}

/* Mensaje de un error al emitir o aprobar el cobro: el 409 de cobro emitido
   dice qué hacer y el 422 (sin monto o con un monto que el servidor no
   acepta) no muestra el texto técnico de la validación. */
export function mensajeErrorCobro(problema) {
  if (esCobroYaEmitido(problema)) {
    return 'Este cobro ya está emitido y el cliente puede tener el link de pago. Para cambiar el monto, anulalo y emitilo de nuevo.'
  }
  if (problema?.status === 422) return 'Indicá un monto a cobrar mayor a 0.'
  return problema?.message
}

/* Pago a devolver (Q1): un cobro online que Mercado Pago aprobó pero que no se
   pudo acreditar a la orden — llegó cuando ya estaba pagada, después de anular
   el cobro o por un monto distinto del cobro vigente (un link viejo). El
   backend lo marca 'duplicado' y lo expone en orden.pagos (PagoResponse); si el
   campo no viene, la lista queda vacía y no se muestra nada. */
export function pagosDuplicados(orden) {
  const pagos = orden?.pagos
  if (!Array.isArray(pagos)) return []
  return pagos.filter((pago) => pago?.estado === 'duplicado')
}

export const ETIQUETA_PAGO_A_DEVOLVER = 'Pago a devolver'

/* Por qué no se acreditó: el motivo lo manda el servidor en el pago
   (`motivo_devolucion`, sale de la auditoría del cobro). Sin motivo no se
   arriesga ninguno. */
export function motivoPagoADevolver(pago, orden) {
  switch (pago?.motivo_devolucion) {
    case 'orden_pagada':
      return 'cuando ya estaba pagada'
    case 'cobro_anulado':
      return 'después de anular el cobro'
    case 'monto_distinto': {
      const costo = montoDelServidor(orden?.costo_final)
      return costo == null
        ? 'por un monto distinto del cobro vigente'
        : `por un monto distinto del cobro vigente ($ ${formatearMontoAR(costo)})`
    }
    default:
      return 'que no se pudo acreditar'
  }
}

// Texto del aviso de devolución: monto, fecha del cobro, por qué no se
// acreditó y la referencia de Mercado Pago cuando viene.
export function textoPagoDuplicado(pago, orden) {
  const monto = formatearMontoAR(pago?.monto)
  const cuando = formatearFechaHora(pago?.fecha_pago ?? pago?.creado_en)
  const referencia = pago?.payment_id ? ` Referencia del pago: ${pago.payment_id}.` : ''
  return `${ETIQUETA_PAGO_A_DEVOLVER}: esta orden recibió un pago online${monto ? ` de $ ${monto}` : ''} el ${cuando} ${motivoPagoADevolver(pago, orden)}. Devolvelo desde tu cuenta de Mercado Pago.${referencia}`
}

const ROL_ADMIN = ['admin', 'administrador']
const ROL_MOSTRADOR = [...ROL_ADMIN, 'recepcion', 'recepcionista']
const ROL_MECANICO = ['mecanico', 'mecánico']

/**
 * Acción destacada de una orden según su etapa y el rol del usuario: lo que "hay que hacer ahora".
 * Devuelve null cuando a ese rol no le toca hacer nada (la tarjeta solo se puede abrir).
 *
 * tipo:
 *  - 'etapa'   → abrir el cambio de etapa con `destino` preseleccionado
 *  - 'asignar' → elegir mecánico
 *  - 'cobro'   → abrir el cobro (emitir, revisar o aprobar; solo mostrador)
 *  - 'abrir'   → ir a la página de la orden (/ordenes/:id) a cargar trabajo
 * `secundaria` (opcional) es una segunda acción del mismo formato.
 */
export function accionPrincipal(orden, rol) {
  if (!orden) return null
  const esAdmin = ROL_ADMIN.includes(rol)
  const esMostrador = ROL_MOSTRADOR.includes(rol)
  const esMecanico = ROL_MECANICO.includes(rol)
  const tieneMecanico = Boolean(orden.mecanico_id || orden.mecanico)

  switch (orden.estado) {
    case 'Pendiente':
      return esMostrador ? { tipo: 'etapa', destino: 'Ingresado', texto: 'Recibir auto' } : null
    case 'Ingresado':
      if (!tieneMecanico) return esMostrador ? { tipo: 'asignar', texto: 'Asignar mecánico' } : null
      return esMecanico ? { tipo: 'etapa', destino: 'En diagnóstico', texto: 'Empezar diagnóstico' } : null
    case 'En diagnóstico':
      return esMecanico
        ? {
            tipo: 'etapa',
            destino: 'Listo',
            texto: 'Marcar listo',
            secundaria: { tipo: 'etapa', destino: 'Esperando repuestos', texto: 'Esperando repuestos' },
            trabajo: { tipo: 'abrir', texto: 'Cargar trabajo' },
          }
        : null
    case 'Esperando repuestos':
      return esMecanico ? { tipo: 'etapa', destino: 'Listo', texto: 'Marcar listo' } : null
    case 'Listo': {
      const cobro = estadoCobro(orden)
      if (cobro === 'sin_cobro') {
        // Con líneas a cotizar el backend rechaza el cobro (409, S3): el botón
        // queda deshabilitado con el motivo y se ofrece ir a cotizar.
        if (esMostrador && Number(orden.lineas_a_cotizar ?? 0) > 0) {
          return {
            tipo: 'cobro',
            texto: 'Emitir cobro',
            deshabilitada: true,
            motivo: MOTIVO_A_COTIZAR,
            trabajo: { tipo: 'abrir', texto: 'Cotizar trabajos' },
          }
        }
        // El mecánico no propone cobros (MC1): con la orden lista no le toca nada.
        return esMostrador ? { tipo: 'cobro', texto: 'Emitir cobro' } : null
      }
      // Solo órdenes viejas con cobro propuesto (ver estadoCobro).
      if (cobro === 'pendiente') {
        if (esAdmin) return { tipo: 'cobro', texto: 'Aprobar cobro' }
        return esMostrador ? { tipo: 'cobro', texto: 'Revisar cobro' } : null
      }
      return esMostrador ? { tipo: 'etapa', destino: 'Entregado', texto: 'Entregar' } : null
    }
    default:
      return null
  }
}

export function nombreEstado(codigo) {
  return ESTADOS_ORDEN.find((estado) => CODIGOS[estado] === codigo) ?? codigo
}

export function desdeApi(orden) {
  return {
    ...orden,
    estado: nombreEstado(orden.estado),
    // El día del ingreso en hora del taller (el datetime del servidor viene
    // en UTC sin zona: recortar el string correría el día en los ingresos
    // de la noche).
    fecha: diaServidor(orden.fecha_ingreso) ?? '',
    descripcion: orden.descripcion_ingreso,
    mecanico: orden.mecanico_nombre ?? '',
    total: Number(orden.costo_final ?? orden.costo_estimado ?? 0),
  }
}

export function historialDesdeApi(item) {
  return {
    ...item,
    estado_anterior: item.estado_anterior ? nombreEstado(item.estado_anterior) : null,
    estado_nuevo: nombreEstado(item.estado_nuevo),
  }
}

export function sePuedeEliminar(orden) {
  return orden?.estado === 'Pendiente'
}

export function sePuedeEditarDetalle(orden) {
  return orden?.estado !== 'Entregado' && orden?.estado !== 'Cancelado'
}

// Línea "a cotizar" (S3): el backend la marca con a_cotizar o con
// precio_unitario null; en ambos casos no suma al total.
export function lineaACotizar(detalle) {
  return detalle?.a_cotizar === true || detalle?.precio_unitario == null
}

/* La acción principal que se puede mostrar: el mecánico no emite, propone ni
   aprueba cobros (el backend le responde 403); por las dudas la acción 'cobro'
   nunca se le ofrece. */
export function accionVisible(orden, rol) {
  const accion = accionPrincipal(orden, rol)
  if (accion?.tipo === 'cobro' && ROL_MECANICO.includes(rol)) return null
  return accion
}

/* Para las tarjetas y filas, donde no entra el motivo de un botón deshabilitado:
   si la acción no se puede hacer todavía, se ofrece la que la destraba (cotizar). */
export function accionEjecutable(orden, rol) {
  const accion = accionVisible(orden, rol)
  return accion?.deshabilitada ? (accion.trabajo ?? null) : accion
}

export function imagenDesdeApi(imagen) {
  return {
    ...imagen,
    etapa: imagen.etapa ? nombreEstado(imagen.etapa) : null,
    url: urlArchivo(imagen.url),
  }
}

// Query del listado; los valores vacíos no viajan.
function consultaListado({ alcance, vehiculoId, limit, offset } = {}) {
  const params = new URLSearchParams()
  if (alcance) params.set('alcance', alcance)
  if (vehiculoId != null && vehiculoId !== '') params.set('vehiculo_id', vehiculoId)
  if (limit != null) params.set('limit', limit)
  if (offset) params.set('offset', offset)
  const texto = params.toString()
  return texto ? `?${texto}` : ''
}

export const ordenesService = {
  imagenes: (ordenId, token) =>
    api.get(`${RECURSO}/${ordenId}/imagenes`, token).then((lista) => lista.map(imagenDesdeApi)),

  subirImagen: (ordenId, archivo, etapa, token, detalleId = null) => {
    const formulario = new FormData()
    formulario.append('archivo', archivo)
    if (etapa) formulario.append('etapa', CODIGOS[etapa] ?? etapa)
    if (detalleId) formulario.append('detalle_id', detalleId)
    return api.subir(`${RECURSO}/${ordenId}/imagenes`, formulario, token).then(imagenDesdeApi)
  },

  quitarImagen: (ordenId, imagenId, token) =>
    api.del(`${RECURSO}/${ordenId}/imagenes/${imagenId}`, token),

  mecanicos: (token) => api.get('/api/v1/users/mecanicos', token),

  historial: (id, token) =>
    api.get(`${RECURSO}/${id}/historial`, token).then((lista) => lista.map(historialDesdeApi)),

  eliminar: (id, token) => api.del(`${RECURSO}/${id}`, token),

  /* Listado del taller, más nuevas primero. Sin filtros trae todas; las
     pantallas piden solo lo que usan: `alcance: 'vigentes'` (abiertas y
     cerradas con el cobro sin cerrar: tablero, Hoy y Dashboard),
     `alcance: 'cerradas'` o `vehiculoId` (el historial de un auto). */
  listar: (token, filtros = {}) =>
    api.get(`${RECURSO}${consultaListado(filtros)}`, token).then((ordenes) => ordenes.map(desdeApi)),

  /* Las cerradas más recientes, paginadas: { items, total } (X-Total-Count). */
  listarCerradas: ({ limit, offset = 0 } = {}, token) =>
    api
      .getConTotal(`${RECURSO}${consultaListado({ alcance: 'cerradas', limit, offset })}`, token)
      .then(({ items, total }) => ({ items: items.map(desdeApi), total })),

  obtener: (id, token) => api.get(`${RECURSO}/${id}`, token).then(desdeApi),

  // El servidor responde 403 si el mecánico manda costo_estimado o costo_final
  // (MC1): el presupuesto viaja solo con `incluirCosto` (administración o
  // recepción) y si hay un monto; si no, la clave no se manda.
  crear: (orden, token, { incluirCosto = false } = {}) => {
    const cuerpo = {
      vehiculo_id: Number(orden.vehiculo_id),
      mecanico_id: orden.mecanico_id ? Number(orden.mecanico_id) : null,
      descripcion_ingreso: orden.descripcion,
    }
    const costo = incluirCosto ? parsearMontoAR(orden.total) || null : null
    if (costo != null) cuerpo.costo_estimado = costo
    return api.post(RECURSO, cuerpo, token).then(desdeApi)
  },

  detalles: (ordenId, token) => api.get(`${RECURSO}/${ordenId}/detalles`, token),

  agregarDetalle: (ordenId, linea, token) => {
    const cuerpo = {
      repuesto_id: linea.repuesto_id ? Number(linea.repuesto_id) : null,
      descripcion: linea.descripcion?.trim() || null,
      cantidad: Number(linea.cantidad) || 1,
    }
    // El mecánico no manda precio (S3): si viene undefined la clave no viaja.
    if (linea.precio_unitario !== undefined) {
      cuerpo.precio_unitario =
        linea.precio_unitario !== '' && linea.precio_unitario != null
          ? parsearMontoAR(linea.precio_unitario)
          : null
    }
    return api.post(`${RECURSO}/${ordenId}/detalles`, cuerpo, token)
  },

  // Cotizar o corregir el precio de una línea (administrador o recepción, S3).
  cotizarDetalle: (ordenId, detalleId, precio, token) =>
    api.patch(
      `${RECURSO}/${ordenId}/detalles/${detalleId}`,
      { precio_unitario: parsearMontoAR(precio) },
      token,
    ),

  quitarDetalle: (ordenId, detalleId, token) =>
    api.del(`${RECURSO}/${ordenId}/detalles/${detalleId}`, token),

  cambiarEstado: (id, estado, comentario, token) =>
    api
      .patch(`${RECURSO}/${id}`, { estado: CODIGOS[estado], comentario_cambio: comentario }, token)
      .then(desdeApi),

  avisos: (id, token) => api.get(`${RECURSO}/${id}/notificaciones`, token),

  enviarAviso: (id, token) => api.post(`${RECURSO}/${id}/notificaciones`, {}, token),

  // Los montos tipeados llegan como texto en formato argentino ("185.000,50")
  // o ya como número: parsearMontoAR resuelve los dos (lib/montos.js).
  emitirCobro: (id, monto, token) =>
    api.post(`${RECURSO}/${id}/cobro`, { monto: parsearMontoAR(monto) }, token).then(desdeApi),

  // `monto` es el del cobro emitido tal como lo mandó el servidor
  // (costo_final): se envía ese número exacto, nunca algo tipeado.
  registrarPagoLocal: (id, { medio, monto, referencia }, token) => {
    const exacto = montoDelServidor(monto)
    if (exacto == null || exacto <= 0) {
      return Promise.reject(new Error('La orden no tiene un cobro emitido con monto válido.'))
    }
    return api
      .post(
        `${RECURSO}/${id}/pago-local`,
        { medio, monto: exacto, referencia: referencia?.trim() || null },
        token,
      )
      .then(desdeApi)
  },

  // Anula el cobro emitido (administración o recepción): el link de pago del
  // cliente deja de servir y las líneas se pueden volver a cambiar.
  anularCobro: (id, token) => api.post(`${RECURSO}/${id}/cobro/anular`, {}, token).then(desdeApi),

  aprobarCobro: (id, monto, token) =>
    api
      .post(`${RECURSO}/${id}/cobro/aprobar`, monto ? { monto: parsearMontoAR(monto) } : {}, token)
      .then(desdeApi),

  // costo_estimado viaja solo con `incluirCosto` (el formulario de la orden de
  // administración o recepción). Sin la opción no se toca el presupuesto: así
  // el mecánico no recibe un 403 (MC1) y asignar un mecánico no pisa el
  // presupuesto con el total de la orden (que puede ser el costo_final).
  actualizar: (id, orden, token, { incluirCosto = false } = {}) => {
    const cuerpo = {
      estado: CODIGOS[orden.estado],
      mecanico_id: orden.mecanico_id ? Number(orden.mecanico_id) : null,
      descripcion_ingreso: orden.descripcion,
    }
    if (incluirCosto) cuerpo.costo_estimado = parsearMontoAR(orden.total) ?? 0
    return api.patch(`${RECURSO}/${id}`, cuerpo, token).then(desdeApi)
  },

  // Entrega estimada (día YYYY-MM-DD): `actualizar` no la reenvía. Se manda al
  // mediodía para que ningún huso la corra de día.
  fijarEntregaEstimada: (id, dia, token) =>
    api.patch(`${RECURSO}/${id}`, { fecha_estimada_entrega: `${dia}T12:00:00` }, token).then(desdeApi),
}
