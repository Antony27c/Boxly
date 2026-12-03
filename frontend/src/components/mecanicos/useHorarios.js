import { useCallback, useMemo, useState } from 'react'
import { useAuth } from '@/context/AuthContext'
import useRecurso from '@/hooks/useRecurso'
import { hoyAR } from '@/lib/fechas'
import { ROLES_ADMIN, ROLES_MOSTRADOR } from '@/routes/navegacion'
import { clientesService } from '@/services/clientes'
import { DIAS_SEMANA, mecanicosService } from '@/services/mecanicos'
import { lunesDe, sumarDias } from '@/utils/fechas'

/**
 * Estado y llamadas de la pantalla de horarios: qué mecánico se mira (el
 * mostrador elige; el mecánico se ve a sí mismo), la semana del calendario,
 * franjas y turnos agrupados por día, y el alta/edición/baja de franjas.
 */
export default function useHorarios() {
  const { token, usuario } = useAuth()
  const esAdmin = ROLES_ADMIN.includes(usuario?.rol)
  const esMostrador = ROLES_MOSTRADOR.includes(usuario?.rol)
  const hoy = hoyAR()

  const [mecanicoId, setMecanicoId] = useState(esMostrador ? null : usuario?.id)
  const [inicioSemana, setInicioSemana] = useState(() => lunesDe(hoy))
  const [enEdicion, setEnEdicion] = useState(null)
  const [aEliminar, setAEliminar] = useState(null)
  const [errorEliminar, setErrorEliminar] = useState('')
  const [procesando, setProcesando] = useState(false)
  const [aviso, setAviso] = useState('')

  const finSemana = sumarDias(inicioSemana, 6)
  const dias = useMemo(
    () => Array.from({ length: 7 }, (_, indice) => sumarDias(inicioSemana, indice)),
    [inicioSemana],
  )

  const cargarMecanicos = useCallback(
    (t) => (esMostrador ? mecanicosService.listar(t) : Promise.resolve(null)),
    [esMostrador],
  )
  const cargarClientes = useCallback((t) => clientesService.listar(t), [])

  const { datos: mecanicos, error: errorMecanicos } = useRecurso(cargarMecanicos)

  // Mecánico efectivo: el elegido a mano o, para mostrador, el primero de la lista.
  const mecanicoElegido = mecanicoId ?? mecanicos?.[0]?.id ?? null

  const cargarCalendario = useCallback(
    (t) =>
      mecanicoElegido
        ? mecanicosService.calendario(mecanicoElegido, { desde: inicioSemana, hasta: finSemana }, t)
        : Promise.resolve(null),
    [mecanicoElegido, inicioSemana, finSemana],
  )

  const { datos: calendario, cargando, error, recargar } = useRecurso(cargarCalendario)
  const { datos: clientes, error: errorClientes } = useRecurso(cargarClientes)

  const clientesPorId = useMemo(() => new Map((clientes ?? []).map((c) => [c.id, c])), [clientes])

  const horarios = useMemo(() => calendario?.horarios ?? [], [calendario])
  const franjasPorDia = useMemo(() => {
    const mapa = DIAS_SEMANA.map(() => [])
    for (const h of horarios) mapa[h.dia_semana]?.push(h)
    for (const lista of mapa) lista.sort((a, b) => a.hora_desde.localeCompare(b.hora_desde))
    return mapa
  }, [horarios])

  const turnosPorDia = useMemo(() => {
    const mapa = new Map(dias.map((dia) => [dia, []]))
    for (const turno of calendario?.turnos ?? []) {
      const fecha = String(turno.fecha_hora).slice(0, 10)
      if (mapa.has(fecha)) mapa.get(fecha).push({ ...turno, hora: String(turno.fecha_hora).slice(11, 16) })
    }
    return mapa
  }, [calendario, dias])

  async function guardarHorario(datos) {
    if (enEdicion?.id) {
      await mecanicosService.actualizarHorario(mecanicoElegido, enEdicion.id, datos, token)
      setAviso('Franja actualizada.')
    } else {
      await mecanicosService.crearHorario(mecanicoElegido, datos, token)
      setAviso('Franja agregada.')
    }
    setEnEdicion(null)
    await recargar()
  }

  function pedirEliminar(franja) {
    setErrorEliminar('')
    setAEliminar(franja)
  }

  async function confirmarEliminar() {
    setProcesando(true)
    setErrorEliminar('')
    try {
      await mecanicosService.eliminarHorario(mecanicoElegido, aEliminar.id, token)
      setAEliminar(null)
      setAviso('Franja eliminada.')
      await recargar()
    } catch (problema) {
      setErrorEliminar(problema.message)
    } finally {
      setProcesando(false)
    }
  }

  const nombreMecanico = calendario
    ? `${calendario.mecanico.nombre} ${calendario.mecanico.apellido}`
    : ''

  return {
    esAdmin,
    esMostrador,
    hoy,
    mecanicos,
    errorMecanicos,
    mecanicoElegido,
    setMecanicoId,
    calendario,
    cargando,
    error,
    recargar,
    errorClientes,
    clientesPorId,
    horarios,
    franjasPorDia,
    turnosPorDia,
    nombreMecanico,
    aviso,
    semana: {
      inicio: inicioSemana,
      fin: finSemana,
      dias,
      anterior: () => setInicioSemana(sumarDias(inicioSemana, -7)),
      actual: () => setInicioSemana(lunesDe(hoy)),
      siguiente: () => setInicioSemana(sumarDias(inicioSemana, 7)),
    },
    edicion: {
      franja: enEdicion,
      editar: setEnEdicion,
      cerrar: () => setEnEdicion(null),
      guardar: guardarHorario,
    },
    eliminacion: {
      franja: aEliminar,
      error: errorEliminar,
      procesando,
      pedir: pedirEliminar,
      confirmar: confirmarEliminar,
      cerrar: () => setAEliminar(null),
    },
  }
}
