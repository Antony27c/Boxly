import { useCallback, useMemo } from 'react'
import { useAvisosStock } from '@/components/inventario/AvisosStock'
import useRecurso from '@/hooks/useRecurso'
import { hoyAR } from '@/lib/fechas'
import { ROLES_ADMIN, ROLES_MOSTRADOR, tieneAcceso } from '@/routes/navegacion'
import { estadoCobro, ordenesService } from '@/services/ordenes'
import { presupuestosService } from '@/services/presupuestos'
import { repuestosService } from '@/services/repuestos'
import { turnosService } from '@/services/turnos'

const CERRADAS = ['Entregado', 'Cancelado']

/** Recepción y administrador: los datos del resumen del día del taller. */
export default function useHoy(usuario) {
  const hoy = hoyAR()
  const rol = usuario?.rol
  const esAdmin = tieneAcceso(ROLES_ADMIN, rol)

  const cargarOrdenes = useCallback((t) => ordenesService.listar(t, { alcance: 'vigentes' }), [])
  const cargarTurnos = useCallback((t) => turnosService.listar({ desde: hoy, hasta: hoy }, t), [hoy])
  const cargarStock = useCallback(
    (t) => (repuestosService.stockBajo ? repuestosService.stockBajo(t) : Promise.resolve([])),
    [],
  )

  const cargarPresupuestos = useCallback((t) => presupuestosService.pendientes(t), [])

  const ordenes = useRecurso(cargarOrdenes)
  const turnos = useRecurso(cargarTurnos)
  const stock = useRecurso(cargarStock)
  // Como los avisos: si falla o tarda, el resto del día se ve igual.
  const presupuestos = useRecurso(cargarPresupuestos)
  // Los avisos no frenan el resto del día: cargan aparte y se muestran cuando llegan.
  const avisos = useAvisosStock(tieneAcceso(ROLES_MOSTRADOR, rol) && Boolean(repuestosService.avisos))

  const datos = useMemo(() => {
    const todos = ordenes.datos ?? []
    const porAntiguedad = (a, b) => String(a.fecha).localeCompare(String(b.fecha)) || a.id - b.id
    return {
      turnosHoy: (turnos.datos ?? [])
        .filter((turno) => turno.fecha === hoy && turno.estado !== 'cancelado')
        .sort((a, b) => String(a.hora).localeCompare(String(b.hora))),
      listos: todos.filter((o) => o.estado === 'Listo').sort(porAntiguedad),
      sinMecanico: todos
        .filter((o) => (o.estado === 'Ingresado' || o.estado === 'Pendiente') && !o.mecanico_id && !o.mecanico)
        .sort(porAntiguedad),
      cobros: esAdmin ? todos.filter((o) => estadoCobro(o) === 'pendiente').sort(porAntiguedad) : [],
      stockBajo: stock.datos ?? [],
    }
  }, [ordenes.datos, turnos.datos, stock.datos, hoy, esAdmin])

  const recursos = [ordenes, turnos, stock]
  return {
    rol,
    esAdmin,
    datos,
    avisos,
    presupuestos: presupuestos.datos ?? [],
    esperando: recursos.some((recurso) => recurso.cargando),
    errores: recursos.map((recurso) => recurso.error).filter(Boolean),
    hayStockBajo: Boolean(repuestosService.stockBajo),
  }
}

// Mecánico: sus órdenes abiertas ordenadas por lo que hay que hacer primero.
// No mira el cobro: el mecánico no ve montos ni propone cobros (MC1), así que
// una orden Listo ya no le pide nada y va al final.
function prioridadMiTrabajo(orden) {
  if (orden.estado === 'En diagnóstico') return 1
  if (orden.estado === 'Esperando repuestos') return 2
  if (orden.estado === 'Ingresado') return 3
  return 4
}

/** Mecánico: sus órdenes abiertas, por prioridad y antigüedad. */
export function useMiTrabajo(usuario) {
  const cargarOrdenes = useCallback((t) => ordenesService.listar(t, { alcance: 'vigentes' }), [])
  const { datos: ordenes, cargando, error, recargar } = useRecurso(cargarOrdenes)

  const mias = useMemo(
    () =>
      (ordenes ?? [])
        .filter((orden) => Number(orden.mecanico_id) === Number(usuario?.id) && !CERRADAS.includes(orden.estado))
        .sort(
          (a, b) =>
            prioridadMiTrabajo(a) - prioridadMiTrabajo(b) ||
            String(a.fecha).localeCompare(String(b.fecha)) ||
            a.id - b.id,
        ),
    [ordenes, usuario?.id],
  )

  return { ordenes, mias, cargando, error, recargar }
}
