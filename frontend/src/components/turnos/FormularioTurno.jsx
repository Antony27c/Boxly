import { useCallback, useMemo, useState } from 'react'
import AutocompleteCliente from '@/components/clientes/AutocompleteCliente'
import Alert from '@/components/ui/Alert'
import Autocomplete from '@/components/ui/Autocomplete'
import Button from '@/components/ui/Button'
import Field from '@/components/ui/Field'
import Select from '@/components/ui/Select'
import Textarea from '@/components/ui/Textarea'
import useRecurso from '@/hooks/useRecurso'
import { SERVICIOS_SUGERIDOS } from '@/services/serviciosTurno'
import { ESTADOS_TURNO, HORARIOS } from '@/services/turnos'
import { vehiculosService } from '@/services/vehiculos'
import { ETIQUETAS_ESTADO } from '@/utils/etiquetas'
import { hoyAR } from '@/lib/fechas'
import { validarTurno } from '@/utils/validation'

export default function FormularioTurno({
  turno,
  esEdicion = false,
  turnos = [],
  fechaSugerida,
  onGuardar,
  onCancelar,
}) {
  const [datos, setDatos] = useState(() => ({
    cliente_id: '',
    vehiculo_id: '',
    fecha: fechaSugerida ?? hoyAR(),
    hora: '',
    servicio: '',
    estado: 'pendiente',
    notas: '',
    ...turno,
  }))
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [guardando, setGuardando] = useState(false)
  // Solo los vehículos del cliente elegido, pedidos al servidor.
  const cargarVehiculos = useCallback(
    (t) =>
      datos.cliente_id
        ? vehiculosService.listarPaginado({ cliente_id: datos.cliente_id, limit: 50 }, t)
        : Promise.resolve(null),
    [datos.cliente_id],
  )
  const { datos: deCliente } = useRecurso(cargarVehiculos, { clave: datos.cliente_id })
  const vehiculosDelCliente = deCliente?.items ?? []

  const ocupados = useMemo(
    () =>
      new Set(
        turnos
          .filter(
            (t) => t.fecha === datos.fecha && t.estado !== 'cancelado' && t.id !== turno?.id,
          )
          .map((t) => t.hora),
      ),
    [turnos, datos.fecha, turno?.id],
  )

  function cambiar(campo, valor) {
    setDatos((previo) => {
      const proximo = { ...previo, [campo]: valor }
      if (campo === 'cliente_id') proximo.vehiculo_id = ''
      return proximo
    })
    if (errores[campo]) setErrores((previo) => ({ ...previo, [campo]: undefined }))
    if (errorApi) setErrorApi('')
  }

  async function enviar(evento) {
    evento.preventDefault()

    const encontrados = validarTurno(datos)
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    setGuardando(true)
    setErrorApi('')
    try {
      await onGuardar({
        cliente_id: datos.cliente_id,
        vehiculo_id: datos.vehiculo_id,
        fecha: datos.fecha,
        hora: datos.hora,
        servicio: datos.servicio.trim(),
        estado: datos.estado,
        notas: datos.notas.trim(),
      })
    } catch (problema) {
      setErrorApi(problema.message)
    } finally {
      setGuardando(false)
    }
  }

  return (
    <form onSubmit={enviar} noValidate className="space-y-4">
      {errorApi && <Alert>{errorApi}</Alert>}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <AutocompleteCliente
          clienteId={datos.cliente_id}
          textoInicial={turno?.cliente ? `${turno.cliente.apellido}, ${turno.cliente.nombre}` : ''}
          onElegir={(cliente) => cambiar('cliente_id', cliente ? cliente.id : '')}
          error={errores.cliente_id}
          disabled={guardando}
        />
        <Select
          label="Vehículo"
          value={datos.vehiculo_id}
          onChange={(e) => cambiar('vehiculo_id', e.target.value)}
          error={errores.vehiculo_id}
          disabled={guardando || !datos.cliente_id}
          ayuda={
            deCliente?.total === 0
              ? 'Este cliente todavía no tiene vehículos cargados.'
              : undefined
          }
          opciones={[
            { valor: '', texto: 'Elegí un vehículo…' },
            ...vehiculosDelCliente.map((vehiculo) => ({
              valor: vehiculo.id,
              texto: `${vehiculo.patente} — ${vehiculo.marca} ${vehiculo.modelo}`,
            })),
          ]}
        />
        <Field
          label="Fecha"
          type="date"
          min={hoyAR()}
          value={datos.fecha}
          onChange={(e) => cambiar('fecha', e.target.value)}
          error={errores.fecha}
          disabled={guardando}
        />
        <Select
          label="Horario"
          value={datos.hora}
          onChange={(e) => cambiar('hora', e.target.value)}
          error={errores.hora}
          disabled={guardando}
          ayuda="Los horarios ocupados no se pueden elegir."
          opciones={[
            { valor: '', texto: 'Elegí un horario…' },
            ...[...HORARIOS, ...(datos.hora && !HORARIOS.includes(datos.hora) ? [datos.hora] : [])]
              .filter((hora) => !ocupados.has(hora) || hora === datos.hora)
              .map((hora) => ({ valor: hora, texto: hora })),
          ]}
        />
      </div>

      <Autocomplete
        label="Servicio"
        value={datos.servicio}
        onChange={(texto) => cambiar('servicio', texto)}
        opciones={SERVICIOS_SUGERIDOS}
        error={errores.servicio}
        disabled={guardando}
        placeholder="Ej.: Service de 60.000 km"
        ayuda="Elegí una sugerencia o escribí el servicio."
        sinResultados="Sin sugerencias: se guarda lo que escribas."
      />

      {esEdicion && (
        <Select
          label="Estado"
          value={datos.estado}
          onChange={(e) => cambiar('estado', e.target.value)}
          disabled={guardando}
          opciones={ESTADOS_TURNO.map((estado) => ({
            valor: estado,
            texto: ETIQUETAS_ESTADO[estado],
          }))}
        />
      )}

      <Textarea
        label="Notas (opcional)"
        value={datos.notas}
        onChange={(e) => cambiar('notas', e.target.value)}
        disabled={guardando}
        placeholder="El cliente deja el vehículo a primera hora."
      />

      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variante="fantasma" onClick={onCancelar} disabled={guardando}>
          Cancelar
        </Button>
        <Button type="submit" cargando={guardando}>
          {guardando ? 'Guardando…' : 'Guardar turno'}
        </Button>
      </div>
    </form>
  )
}
