import { ordenesService } from '@/services/ordenes'

// El tablero trabaja con las órdenes vigentes (abiertas y cerradas con el cobro
// sin cerrar); de las cerradas alcanzan las más recientes para "Ver cerradas".
// El historial completo de un auto se ve con ?vehiculo= (o desde su ficha).
export const LIMITE_CERRADAS = 100

/* Con ?vehiculo= se piden todas las órdenes de ese auto; si no, las vigentes
   más las últimas cerradas, sin repetir las que vienen en las dos listas. */
export async function cargarTablero(token, vehiculoId) {
  if (vehiculoId) return { lista: await ordenesService.listar(token, { vehiculoId }), cerradasTotal: 0 }
  const [vigentes, cerradas] = await Promise.all([
    ordenesService.listar(token, { alcance: 'vigentes' }),
    ordenesService.listarCerradas({ limit: LIMITE_CERRADAS }, token),
  ])
  const ids = new Set(vigentes.map((orden) => orden.id))
  return {
    lista: [...vigentes, ...cerradas.items.filter((orden) => !ids.has(orden.id))],
    cerradasTotal: cerradas.total,
  }
}
