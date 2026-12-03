import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { clientesService } from '@/services/clientes'
import { vehiculosService } from '@/services/vehiculos'
import { MENSAJE_FORMATO_PATENTE, PATENTE, normalizarPatente } from './formato'
import { PATENTE_NUEVA, armarOpcionesPatente } from './opcionesPatente'

// Sugerencias de patente: cuántos autos se piden y cuánto se espera al tipear.
const LIMITE_SUGERENCIAS = 20
const ESPERA_SUGERENCIAS_MS = 250

/**
 * Paso 1 del ingreso rápido: la patente, su búsqueda (sola con debounce o con
 * "Buscar"), las sugerencias y el vehículo elegido con su titular.
 * `limpiarError` borra el error de la patente que marcó la validación.
 */
export default function usePatenteIngreso({ abierto, inicial, token, limpiarError }) {
  const consultaPatente = useRef(0)
  // Patente confirmada como "nueva" desde una sugerencia: frena la búsqueda
  // automática para que no vuelva a preguntar por la misma chapa.
  const placaNueva = useRef('')
  // Última patente que se buscó en el servidor: la búsqueda automática no la
  // repite (sin esto, tras "Buscar" el debounce volvía a buscarla y volvía a
  // montar los bloques del cliente, borrando lo que ya se había tipeado).
  const patenteBuscada = useRef('')

  const [patente, setPatente] = useState('')
  const [vehiculo, setVehiculo] = useState(null)
  const [titular, setTitular] = useState(null)
  const [busqueda, setBusqueda] = useState('ociosa') // ociosa | buscando | encontrada | nueva | error
  const [errorBusqueda, setErrorBusqueda] = useState('')
  // Sugerencias: los autos que devolvió el servidor para `sugerenciasDe`.
  const [sugeridos, setSugeridos] = useState({ texto: '', vehiculos: [] })
  // true solo mientras viaja la carga inicial del vehículo del turno:
  // bloquea la patente para que una búsqueda a mano no pise ese resultado.
  const [cargandoVehiculoTurno, setCargandoVehiculoTurno] = useState(false)

  // Cada apertura arranca limpio ("ajustar estado durante el render").
  const [previoAbierto, setPrevioAbierto] = useState(false)
  if (abierto !== previoAbierto) {
    setPrevioAbierto(abierto)
    if (abierto) {
      setPatente('')
      setVehiculo(null)
      setTitular(null)
      setBusqueda('ociosa')
      setErrorBusqueda('')
      setSugeridos({ texto: '', vehiculos: [] })
      setCargandoVehiculoTurno(Boolean(inicial?.vehiculoId))
    }
  }

  useEffect(() => {
    if (!abierto) return
    placaNueva.current = ''
    patenteBuscada.current = ''
  }, [abierto])

  /** Carga el vehículo que trae el turno; si falla, el que llama muestra el error. */
  const cargarVehiculoTurno = useCallback(
    (vehiculoId) =>
      vehiculosService
        .obtener(vehiculoId, token)
        .then(async (encontrado) => {
          setVehiculo(encontrado)
          setPatente(encontrado.patente ?? '')
          setBusqueda('encontrada')
          try {
            setTitular(await clientesService.obtener(encontrado.cliente_id, token))
          } catch {
            setTitular(null)
          }
        })
        .finally(() => setCargandoVehiculoTurno(false)),
    [token],
  )

  // Elige el vehículo y trae su titular, salvo que mientras tanto haya otra consulta.
  const usarVehiculo = useCallback(
    (encontrado, numero) => {
      setVehiculo(encontrado)
      setTitular(null)
      setBusqueda('encontrada')
      clientesService
        .obtener(encontrado.cliente_id, token)
        .then((c) => {
          if (consultaPatente.current === numero) setTitular(c)
        })
        .catch(() => {})
    },
    [token],
  )

  const buscar = useCallback(
    async (limpia) => {
      const numero = ++consultaPatente.current
      patenteBuscada.current = limpia
      setBusqueda('buscando')
      setErrorBusqueda('')
      try {
        const lista = await vehiculosService.buscar(limpia, token)
        if (numero !== consultaPatente.current) return
        const exacto = (lista ?? []).find((v) => normalizarPatente(v.patente) === limpia) ?? null
        if (exacto) {
          usarVehiculo(exacto, numero)
        } else {
          setVehiculo(null)
          setTitular(null)
          setBusqueda('nueva')
        }
      } catch (problema) {
        if (numero !== consultaPatente.current) return
        setVehiculo(null)
        setTitular(null)
        setBusqueda('error')
        setErrorBusqueda(problema.message)
      }
    },
    [token, usarVehiculo],
  )

  // Las sugerencias las busca el servidor (?q=) con el texto tipeado, en vez
  // de bajar todos los autos y clientes del taller. `catalogosListos` evita
  // ofrecer "patente nueva" antes de saber qué autos coinciden.
  const limpiaSugerencias = normalizarPatente(patente)
  useEffect(() => {
    if (!abierto || limpiaSugerencias.length < 2 || sugeridos.texto === limpiaSugerencias) return
    let vigente = true
    const temporizador = setTimeout(() => {
      vehiculosService
        .buscar(limpiaSugerencias, token, LIMITE_SUGERENCIAS)
        .catch(() => [])
        .then((lista) => {
          if (vigente) {
            setSugeridos({ texto: limpiaSugerencias, vehiculos: Array.isArray(lista) ? lista : [] })
          }
        })
    }, ESPERA_SUGERENCIAS_MS)
    return () => {
      vigente = false
      clearTimeout(temporizador)
    }
  }, [abierto, limpiaSugerencias, sugeridos.texto, token])
  const catalogosListos = sugeridos.texto === limpiaSugerencias
  const vehiculosBase = sugeridos.vehiculos
  const opciones = useMemo(
    () => armarOpcionesPatente({ patente, catalogosListos, vehiculosBase }),
    [catalogosListos, patente, vehiculosBase],
  )

  function elegirSugerencia(opcion) {
    if (opcion.valor === PATENTE_NUEVA) {
      const limpia = opcion.patente ?? normalizarPatente(opcion.texto)
      placaNueva.current = limpia
      consultaPatente.current += 1
      setPatente(limpia)
      setVehiculo(null)
      setTitular(null)
      setBusqueda('nueva')
      setErrorBusqueda('')
      return
    }
    const encontrado =
      opcion.vehiculo ?? vehiculosBase.find((v) => Number(v.id) === Number(opcion.valor))
    if (encontrado) {
      setErrorBusqueda('')
      usarVehiculo(encontrado, ++consultaPatente.current)
    }
  }

  function cambiar(valor) {
    const limpio = normalizarPatente(valor)
    placaNueva.current = ''
    if (limpio !== patenteBuscada.current) patenteBuscada.current = ''
    consultaPatente.current += 1
    setPatente(limpio)
    setErrorBusqueda('')
    limpiarError()
    if (!PATENTE.test(limpio)) setBusqueda('ociosa')
  }

  // Al salir del campo con un valor escrito pero inválido recién ahí
  // aparece el error de formato; vacío o válido no muestran nada.
  function salir() {
    const limpio = normalizarPatente(patente)
    if (limpio && !PATENTE.test(limpio)) setErrorBusqueda(MENSAJE_FORMATO_PATENTE)
  }

  // Al escribir la patente se busca sola (debounce ~300ms); `vehiculo`
  // elegido frena la búsqueda. El estado 'ociosa' lo deja `cambiar`
  // cuando el texto deja de tener formato válido.
  useEffect(() => {
    if (!abierto || vehiculo) return
    const limpia = normalizarPatente(patente)
    const yaResuelta = () => placaNueva.current === limpia || patenteBuscada.current === limpia
    if (!PATENTE.test(limpia) || yaResuelta()) return
    const temporizador = setTimeout(() => {
      // Mientras corría la espera la persona pudo elegir "patente nueva" o
      // tocar "Buscar": en esos casos no hay nada que buscar.
      if (!yaResuelta()) buscar(limpia)
    }, 300)
    return () => clearTimeout(temporizador)
  }, [abierto, patente, vehiculo, buscar])

  function buscarAhora() {
    const limpia = normalizarPatente(patente)
    if (!limpia) {
      setErrorBusqueda('Escribí la patente.')
      return
    }
    if (!PATENTE.test(limpia)) {
      setBusqueda('error')
      setErrorBusqueda(MENSAJE_FORMATO_PATENTE)
      return
    }
    buscar(limpia)
  }

  function cambiarVehiculo() {
    placaNueva.current = ''
    patenteBuscada.current = ''
    setVehiculo(null)
    setTitular(null)
    setPatente('')
    setBusqueda('ociosa')
    setErrorBusqueda('')
  }

  return {
    patente,
    vehiculo,
    titular,
    busqueda,
    errorBusqueda,
    catalogosListos,
    cargandoVehiculoTurno,
    opciones,
    cargarVehiculoTurno,
    cambiar,
    salir,
    elegirSugerencia,
    buscarAhora,
    cambiarVehiculo,
  }
}
