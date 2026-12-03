import { api } from '@/lib/api'

// Salud de la plataforma (superadmin) y respaldo del propio taller
// (administrador), docs/Plataforma.md P3.
const SISTEMA = '/api/v1/plataforma/sistema'
const RESPALDO = '/api/v1/taller/respaldo'

export const sistemaService = {
  obtener: (token) => api.get(SISTEMA, token),
  // Respaldo completo (ZIP con un CSV por tabla), con el nombre del servidor.
  descargarRespaldo: (token) => api.descargar(RESPALDO, token, 'boxly-respaldo.zip'),
}
