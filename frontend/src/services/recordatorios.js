import { api } from '@/lib/api'

const ruta = (vehiculoId) => `/api/v1/vehiculos/${vehiculoId}/recordatorios`

export const recordatoriosService = {
  listar: (vehiculoId, token) => api.get(ruta(vehiculoId), token),
  crear: (vehiculoId, datos, token) => api.post(ruta(vehiculoId), datos, token),
  eliminar: (vehiculoId, id, token) => api.del(`${ruta(vehiculoId)}/${id}`, token),
}
