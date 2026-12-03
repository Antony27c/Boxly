import { api } from '@/lib/api'

// Dos ámbitos (docs/Plataforma.md, P3): la auditoría del propio taller
// (administrador) y la de toda la plataforma (superadmin, filtro taller_id).
const RECURSOS = {
  taller: '/api/v1/taller/auditoria',
  plataforma: '/api/v1/plataforma/auditoria',
}

function recurso(ambito) {
  return RECURSOS[ambito] ?? RECURSOS.taller
}

/* Query del listado y de la exportación: limit/offset más los filtros del
   contrato (entidad, metodo, desde, hasta, solo_errores y, solo en plataforma,
   taller_id). Los valores vacíos no viajan, igual que en services/usuarios.js. */
function aParams({ limit, offset, ...filtros }) {
  const params = new URLSearchParams()
  if (limit != null) params.set('limit', limit)
  if (offset != null) params.set('offset', offset)
  for (const [clave, valor] of Object.entries(filtros)) {
    if (valor !== undefined && valor !== null && valor !== '') params.set(clave, valor)
  }
  return params
}

// taller_id solo existe en la auditoría de plataforma; en la del taller el
// servidor ya la limita a la sesión y el filtro no aplica.
function consulta(ambito, params) {
  const limpio = { ...params }
  if (ambito !== 'plataforma') delete limpio.taller_id
  const texto = aParams(limpio).toString()
  return texto ? `?${texto}` : ''
}

export const auditoriaService = {
  // Listado paginado: devuelve { items, total } (total del header X-Total-Count).
  listar: (ambito, params = {}, token) => {
    return api.getConTotal(`${recurso(ambito)}${consulta(ambito, params)}`, token)
  },

  /* Los mismos filtros, sin paginar (el servidor corta en 10.000 filas). El
     archivo se descarga con el nombre que manda Content-Disposition. */
  exportar: (ambito, params = {}, token) =>
    api.descargar(`${recurso(ambito)}/exportar${consulta(ambito, params)}`, token, 'auditoria.csv'),
}
