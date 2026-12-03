import { api } from '@/lib/api'

const RECURSO = '/api/v1/clientes'

/* Arma la query de un listado paginado: limit/offset más filtros extra.
   Devuelve { items, total } gracias a api.getConTotal. */
function aParamsPaginacion({ limit, offset, ...filtros }) {
  const params = new URLSearchParams()
  if (limit != null) params.set('limit', limit)
  if (offset != null) params.set('offset', offset)
  for (const [clave, valor] of Object.entries(filtros)) {
    if (valor !== undefined && valor !== null && valor !== '') params.set(clave, valor)
  }
  return params
}

/* Opción de un Autocomplete de clientes: "Apellido, Nombre" y el DNI. */
export function opcionCliente(cliente) {
  return {
    valor: String(cliente.id),
    texto: `${cliente.apellido}, ${cliente.nombre}`,
    detalle: cliente.dni ? `DNI ${cliente.dni}` : undefined,
    cliente,
  }
}

function listarPaginado(params = {}, token) {
  const consulta = aParamsPaginacion(params).toString()
  return api.getConTotal(`${RECURSO}${consulta ? `?${consulta}` : ''}`, token)
}

export const clientesService = {
  listar: (token) => api.get(RECURSO, token),

  listarPaginado,

  // Sugerencias para elegir un cliente: las busca el servidor (?q=) y trae
  // pocas, en vez de bajar todos los clientes para filtrarlos acá.
  buscarOpciones: (q, token, limite = 8) =>
    listarPaginado({ q, limit: limite }, token).then(({ items }) => items.map(opcionCliente)),

  // Cuántos clientes hay (X-Total-Count de una página de uno).
  contar: (token) => listarPaginado({ limit: 1 }, token).then(({ total }) => total),

  obtener: (id, token) => api.get(`${RECURSO}/${id}`, token),

  crear: (cliente, token) => api.post(RECURSO, cliente, token),

  actualizar: (id, cliente, token) => api.put(`${RECURSO}/${id}`, cliente, token),

  invitar: (id, token) => api.post(`${RECURSO}/${id}/invitacion`, {}, token),

  eliminar: (id, token) => api.del(`${RECURSO}/${id}`, token),
}
