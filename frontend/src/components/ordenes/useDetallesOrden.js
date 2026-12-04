import { useCallback, useMemo, useState } from 'react'
import { useAuth } from '@/context/AuthContext'
import useRecurso from '@/hooks/useRecurso'
import { tieneCodigo } from '@/lib/api'
import { formatearMontoAR, MENSAJE_MONTO_INVALIDO, parsearMontoAR } from '@/lib/montos'
import { ROLES_MECANICO, ROLES_MOSTRADOR, tieneAcceso } from '@/routes/navegacion'
import {
  AVISO_COBRO_EMITIDO,
  CODIGO_COBRO_EMITIDO,
  cobroEmitido,
  estadoCobro,
  lineaACotizar,
  ordenesService,
  sePuedeEditarDetalle,
} from '@/services/ordenes'
import { repuestosService } from '@/services/repuestos'
import { pesos } from '@/utils/formato'
import { sumarLineas } from './useTotalLineas'

const VACIO = {
  tipo: 'trabajo',
  repuesto_id: '',
  descripcion: '',
  cantidad: '1',
  precio_unitario: '',
}

const ORDEN_PAGADA = 'La orden ya está pagada'

/**
 * Líneas de una orden: listado, alta (trabajo o repuesto), quitar y cotizar
 * las que quedaron "a cotizar". onCambio avisa a la página que cambiaron las
 * líneas (el total, las líneas a cotizar y con eso si se puede cobrar), para
 * que vuelva a leer la orden.
 */
export default function useDetallesOrden(orden, onCambio) {
  const { token, usuario } = useAuth()
  const editable = sePuedeEditarDetalle(orden)
  // S3 y MC1: el mecánico no carga ni ve precios (el backend no se los manda);
  // elige el repuesto y la cantidad, y administración y recepción cotizan.
  const esMecanico = tieneAcceso(ROLES_MECANICO, usuario?.rol)
  const verPrecios = !esMecanico
  // Con la orden pagada las líneas quedan fijas: se ven los botones, pero
  // deshabilitados y con la explicación (el backend también lo rechaza).
  const pagada = Boolean(orden.pagada) || estadoCobro(orden) === 'pagada'
  // Lo mismo con el cobro emitido: hay que anularlo antes. Si la orden que se
  // tiene está vieja y el servidor responde 409 cobro_emitido, se bloquea igual.
  const [emitidoEnServidor, setEmitidoEnServidor] = useState(false)
  const bloqueo = pagada
    ? { titulo: ORDEN_PAGADA, aviso: `${ORDEN_PAGADA}: no se pueden agregar ni quitar líneas.` }
    : cobroEmitido(orden) || emitidoEnServidor
      ? { titulo: 'El cobro ya está emitido', aviso: AVISO_COBRO_EMITIDO }
      : null
  const puedeCotizar = editable && !bloqueo && tieneAcceso(ROLES_MOSTRADOR, usuario?.rol)

  const cargarDetalles = useCallback((t) => ordenesService.detalles(orden.id, t), [orden.id])
  const { datos: detalles, cargando, error, recargar } = useRecurso(cargarDetalles)

  const [datos, setDatos] = useState(VACIO)
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [quitando, setQuitando] = useState(null)
  const [textoRepuesto, setTextoRepuesto] = useState('')
  const [repuestoElegido, setRepuestoElegido] = useState(null)
  const [cotizando, setCotizando] = useState(null)
  const [precioCotizar, setPrecioCotizar] = useState('')
  const [guardandoCotizar, setGuardandoCotizar] = useState(null)

  // Busca en el servidor (?q=) solo los repuestos activos que coinciden.
  const buscarRepuestos = useCallback(
    (q) =>
      repuestosService.listarPaginado({ q, solo_activos: true, limit: 10 }, token).then(({ items }) =>
        items.map((repuesto) => ({
          valor: repuesto.id,
          texto: repuesto.nombre,
          detalle: [
            repuesto.codigo,
            verPrecios ? pesos(repuesto.precio) : null,
            `stock ${repuesto.stock ?? 0}`,
          ]
            .filter(Boolean)
            .join(' · '),
          repuesto,
        })),
      ),
    [token, verPrecios],
  )

  function elegirRepuesto(repuesto) {
    setRepuestoElegido(repuesto)
    setDatos((previo) => ({
      ...previo,
      repuesto_id: repuesto ? repuesto.id : '',
      precio_unitario: repuesto ? formatearMontoAR(repuesto.precio) : '',
    }))
    setErrores((previo) => ({ ...previo, repuesto_id: undefined, precio_unitario: undefined }))
    if (errorApi) setErrorApi('')
  }

  // Mismo cálculo que precarga el cobro y que el total del portal (backend):
  // las líneas a cotizar no suman.
  const totalLineas = useMemo(() => sumarLineas(detalles), [detalles])
  const lineasACotizar = useMemo(() => (detalles ?? []).filter(lineaACotizar).length, [detalles])

  function cambiar(campo, valor) {
    setDatos((previo) => ({ ...previo, [campo]: valor }))
    if (errores[campo]) setErrores((previo) => ({ ...previo, [campo]: undefined }))
    if (errorApi) setErrorApi('')
  }

  function validar() {
    const encontrados = {}
    const cantidad = Number(datos.cantidad)
    if (!Number.isInteger(cantidad) || cantidad < 1) {
      encontrados.cantidad = 'La cantidad debe ser un número entero mayor a 0.'
    }
    if (datos.tipo === 'repuesto') {
      if (!datos.repuesto_id) encontrados.repuesto_id = 'Elegí el repuesto.'
    } else if (!datos.descripcion.trim()) {
      encontrados.descripcion = 'Describí el trabajo.'
    }
    // El mecánico no valida precio: no lo carga (el repuesto toma el del
    // inventario y la mano de obra queda a cotizar por recepción).
    if (!esMecanico) {
      if (String(datos.precio_unitario).trim() === '') {
        encontrados.precio_unitario = 'Ingresá el precio.'
      } else if (parsearMontoAR(datos.precio_unitario) === null) {
        encontrados.precio_unitario = MENSAJE_MONTO_INVALIDO
      }
    }
    return encontrados
  }

  // 409 cobro_emitido: en vez del texto del servidor se muestra el aviso de
  // líneas bloqueadas y se le pide a la página que relea la orden.
  function manejarError(problema) {
    if (tieneCodigo(problema, CODIGO_COBRO_EMITIDO)) {
      setEmitidoEnServidor(true)
      setErrorApi('')
      onCambio?.()
      return
    }
    setErrorApi(problema.message)
  }

  async function agregar(evento) {
    evento.preventDefault()
    if (bloqueo) return
    const encontrados = validar()
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    setGuardando(true)
    setErrorApi('')
    try {
      await ordenesService.agregarDetalle(
        orden.id,
        {
          repuesto_id: datos.tipo === 'repuesto' ? datos.repuesto_id : null,
          descripcion: datos.tipo === 'trabajo' ? datos.descripcion : '',
          cantidad: datos.cantidad,
          ...(esMecanico ? {} : { precio_unitario: parsearMontoAR(datos.precio_unitario) }),
        },
        token,
      )
      setDatos(VACIO)
      setTextoRepuesto('')
      setRepuestoElegido(null)
      await recargar()
      onCambio?.()
    } catch (problema) {
      manejarError(problema)
    } finally {
      setGuardando(false)
    }
  }

  async function quitar(detalle) {
    if (bloqueo) return
    setQuitando(detalle.id)
    setErrorApi('')
    try {
      await ordenesService.quitarDetalle(orden.id, detalle.id, token)
      await recargar()
      onCambio?.()
    } catch (problema) {
      manejarError(problema)
    } finally {
      setQuitando(null)
    }
  }

  function abrirCotizar(detalle) {
    setCotizando(detalle.id)
    setPrecioCotizar('')
    setErrorApi('')
  }

  async function cotizar(evento, detalle) {
    evento.preventDefault()
    const precio = parsearMontoAR(precioCotizar)
    if (precio === null) {
      setErrorApi(precioCotizar.trim() ? MENSAJE_MONTO_INVALIDO : 'Ingresá el precio.')
      return
    }
    setGuardandoCotizar(detalle.id)
    setErrorApi('')
    try {
      await ordenesService.cotizarDetalle(orden.id, detalle.id, precio, token)
      setCotizando(null)
      setPrecioCotizar('')
      await recargar()
      onCambio?.()
    } catch (problema) {
      setErrorApi(problema.message)
    } finally {
      setGuardandoCotizar(null)
    }
  }

  return {
    editable,
    esMecanico,
    verPrecios,
    bloqueo,
    puedeCotizar,
    detalles,
    cargando,
    error,
    recargar,
    errorApi,
    totalLineas,
    lineasACotizar,
    quitar,
    quitando,
    nuevaLinea: {
      datos,
      errores,
      guardando,
      cambiar,
      agregar,
      textoRepuesto,
      setTextoRepuesto,
      buscarRepuestos,
      elegirRepuesto,
      repuestoElegido,
    },
    cotizacion: {
      cotizando,
      precio: precioCotizar,
      setPrecio: setPrecioCotizar,
      guardando: guardandoCotizar,
      abrir: abrirCotizar,
      cerrar: () => setCotizando(null),
      cotizar,
    },
  }
}
