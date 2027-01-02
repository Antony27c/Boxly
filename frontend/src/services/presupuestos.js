import { api } from '@/lib/api'
import { imagenDesdeApi } from '@/services/ordenes'

export function presupuestoDesdeApi(presupuesto) {
  return {
    ...presupuesto,
    items: presupuesto.items.map((item) => ({ ...item, fotos: (item.fotos ?? []).map(imagenDesdeApi) })),
  }
}

/* Cómo quedó: esperando, aceptado, en parte, no aceptado o anulado. */
export function resultadoPresupuesto({ estado, items }) {
  if (estado === 'enviado') return { texto: 'Espera respuesta', tono: 'ambar' }
  if (estado === 'anulado') return { texto: 'Anulado', tono: 'neutro' }
  const aceptados = items.filter((item) => item.aceptado).length
  if (aceptados === items.length) return { texto: 'Aceptado', tono: 'ok' }
  if (aceptados > 0) return { texto: 'Aceptado en parte', tono: 'ok' }
  return { texto: 'No aceptado', tono: 'peligro' }
}

const delTaller = (ordenId) => `/api/v1/ordenes/${ordenId}/presupuestos`
const delCliente = (ordenId) => `/api/v1/mis-ordenes/${ordenId}/presupuestos`

export const presupuestosService = {
  listar: (ordenId, token) =>
    api.get(delTaller(ordenId), token).then((lista) => lista.map(presupuestoDesdeApi)),
  enviar: (ordenId, token) => api.post(delTaller(ordenId), undefined, token),
  anular: (ordenId, id, token) => api.post(`${delTaller(ordenId)}/${id}/anular`, undefined, token),
  marcarVisto: (ordenId, id, token) => api.post(`${delTaller(ordenId)}/${id}/visto`, undefined, token),
  anotarRespuesta: (ordenId, id, { decisiones, medio }, token) =>
    api.post(`${delTaller(ordenId)}/${id}/respuesta`, { decisiones, medio }, token),
  pendientes: (token) => api.get('/api/v1/presupuestos/pendientes', token),

  responder: (ordenId, id, decisiones, token) =>
    api.post(`${delCliente(ordenId)}/${id}/respuesta`, { decisiones }, token),
  consultar: (ordenId, id, texto, token) =>
    api.post(`${delCliente(ordenId)}/${id}/consulta`, { texto }, token),
}
