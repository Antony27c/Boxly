import { api } from '@/lib/api'
import { desdeApi } from '@/services/ordenes'

const RECURSO = '/api/v1/vehiculos'

function normalizar(vehiculo) {
  return {
    ...vehiculo,
    patente: vehiculo.patente.toUpperCase().replace(/\s/g, ''),
    cliente_id: Number(vehiculo.cliente_id),
    anio: vehiculo.anio ? Number(vehiculo.anio) : null,
  }
}

export const vehiculosService = {
  listar: (token) => api.get(RECURSO, token),

  /* Página del servidor con filtros (`q`: patente, marca o modelo;
     `cliente_id`). Devuelve { items, total } (X-Total-Count). */
  listarPaginado: ({ limit, offset, q, cliente_id } = {}, token) => {
    const params = new URLSearchParams()
    if (limit != null) params.set('limit', limit)
    if (offset != null) params.set('offset', offset)
    if (q) params.set('q', q)
    if (cliente_id) params.set('cliente_id', cliente_id)
    const consulta = params.toString()
    return api.getConTotal(`${RECURSO}${consulta ? `?${consulta}` : ''}`, token)
  },

  obtener: (id, token) => api.get(`${RECURSO}/${id}`, token),

  // Búsqueda del servidor (patente, marca, modelo), hasta `limite` resultados.
  buscar: (q, token, limite = 10) =>
    api.get(`${RECURSO}?${new URLSearchParams({ q, limit: String(limite) })}`, token),

  crear: (vehiculo, token) => api.post(RECURSO, normalizar(vehiculo), token),

  actualizar: (id, vehiculo, token) =>
    api.put(`${RECURSO}/${id}`, normalizar(vehiculo), token),

  eliminar: (id, token) => api.del(`${RECURSO}/${id}`, token),

  historial: (id, token) =>
    api
      .get(`${RECURSO}/${id}/ordenes`, token)
      .then((ordenes) =>
        ordenes.map(desdeApi).sort((a, b) => b.fecha.localeCompare(a.fecha)),
      ),
}
