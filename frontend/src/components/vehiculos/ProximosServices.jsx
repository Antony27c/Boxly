import { useCallback, useState } from 'react'
import Alert from '@/components/ui/Alert'
import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import Field from '@/components/ui/Field'
import Select from '@/components/ui/Select'
import { useAuth } from '@/context/AuthContext'
import useRecurso from '@/hooks/useRecurso'
import { formatearFecha, hoyAR } from '@/lib/fechas'
import { recordatoriosService } from '@/services/recordatorios'

const PLAZOS = [
  { valor: '3', texto: 'En 3 meses' },
  { valor: '6', texto: 'En 6 meses' },
  { valor: '12', texto: 'En 1 año' },
  { valor: 'otra', texto: 'Otra fecha' },
]

const SUGERENCIAS = [
  'Cambio de aceite y filtro',
  'Service completo',
  'Correa de distribución',
  'Pastillas de freno',
  'Alineación y balanceo',
  'Batería',
]

const CONTACTO = {
  telegram: 'Se le avisa por Telegram 7 días antes.',
  email: 'Se le avisa por correo 7 días antes.',
}

const VACIO = { trabajo: '', plazo: '6', fecha: '', km: '' }

// "2026-08-31" + 6 meses = "2027-02-28": si el día no existe, el último del mes.
function sumarMeses(fecha, meses) {
  const [anio, mes, dia] = fecha.split('-').map(Number)
  const ultimo = new Date(Date.UTC(anio, mes - 1 + meses + 1, 0)).getUTCDate()
  return new Date(Date.UTC(anio, mes - 1 + meses, Math.min(dia, ultimo))).toISOString().slice(0, 10)
}

function Formulario({ ocupado, onGuardar, onCancelar }) {
  const [datos, setDatos] = useState(VACIO)
  const [errores, setErrores] = useState({})
  const hoy = hoyAR()
  const cambiar = (campo) => (evento) => setDatos((d) => ({ ...d, [campo]: evento.target.value }))

  function enviar(evento) {
    evento.preventDefault()
    const trabajo = datos.trabajo.trim()
    const fecha = datos.plazo === 'otra' ? datos.fecha : sumarMeses(hoy, Number(datos.plazo))
    const nuevos = {}
    if (trabajo.length < 2) nuevos.trabajo = 'Escribí qué le toca.'
    if (!fecha || fecha <= hoy) nuevos.fecha = 'Elegí una fecha posterior a hoy.'
    setErrores(nuevos)
    if (Object.keys(nuevos).length === 0) onGuardar({ trabajo, fecha, km: datos.km ? Number(datos.km) : null })
  }

  return (
    <form onSubmit={enviar} noValidate className="grid grid-cols-1 gap-4 border-b border-graphite-700 p-4 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <Field
          label="Qué le toca"
          list="trabajos-de-service"
          maxLength={120}
          placeholder="Ej.: Cambio de aceite y filtro"
          value={datos.trabajo}
          onChange={cambiar('trabajo')}
          error={errores.trabajo}
        />
        <datalist id="trabajos-de-service">
          {SUGERENCIAS.map((texto) => (
            <option key={texto} value={texto} />
          ))}
        </datalist>
      </div>
      <Select label="Cuándo" opciones={PLAZOS} value={datos.plazo} onChange={cambiar('plazo')} />
      {datos.plazo === 'otra' && (
        <Field label="Fecha" type="date" min={hoy} value={datos.fecha} onChange={cambiar('fecha')} error={errores.fecha} />
      )}
      <Field
        label="Kilómetros (opcional)"
        type="number"
        inputMode="numeric"
        min="1"
        max="2000000"
        placeholder="Ej.: 60000"
        value={datos.km}
        onChange={cambiar('km')}
      />
      <div className="flex gap-2 sm:col-span-2">
        <Button type="submit" cargando={ocupado}>
          Programar aviso
        </Button>
        <Button type="button" variante="fantasma" onClick={onCancelar}>
          Cancelar
        </Button>
      </div>
    </form>
  )
}

// Próximos services del vehículo. Si el plan no los incluye o no se pueden
// consultar, no se muestra nada: la ficha funciona igual.
export default function ProximosServices({ vehiculoId, puedeEditar = false }) {
  const { token } = useAuth()
  const cargar = useCallback((t) => recordatoriosService.listar(vehiculoId, t), [vehiculoId])
  const { datos, recargar } = useRecurso(cargar, { clave: vehiculoId })
  const [abierto, setAbierto] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')

  if (!datos?.disponible) return null

  async function ejecutar(accion) {
    setOcupado(true)
    setError('')
    try {
      await accion()
      await recargar()
      return true
    } catch (problema) {
      setError(problema.message)
      return false
    } finally {
      setOcupado(false)
    }
  }

  async function guardar(nuevo) {
    if (await ejecutar(() => recordatoriosService.crear(vehiculoId, nuevo, token))) setAbierto(false)
  }

  return (
    <section className="mt-8" aria-label="Próximos services">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-semibold">Próximos services</h2>
          <p className="mt-1 text-sm text-muted">
            {CONTACTO[datos.contacto] ?? 'El dueño no tiene correo ni Telegram: cargale un correo para que le llegue el aviso.'}
          </p>
        </div>
        {puedeEditar && !abierto && (
          <Button variante="secundario" onClick={() => setAbierto(true)}>
            Programar service
          </Button>
        )}
      </div>
      {error && (
        <div className="mt-3">
          <Alert>{error}</Alert>
        </div>
      )}
      <div className="mt-4 overflow-hidden rounded-box border border-graphite-700 bg-graphite-800">
        {abierto && <Formulario ocupado={ocupado} onGuardar={guardar} onCancelar={() => setAbierto(false)} />}
        {datos.items.length === 0 ? (
          <p className="p-4 text-sm text-muted">Todavía no hay ninguno programado.</p>
        ) : (
          <ul className="divide-y divide-dashed divide-graphite-700">
            {datos.items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                <div className="min-w-0 flex-1 basis-48">
                  <p className="break-words">{item.trabajo}</p>
                  <p className="text-sm text-muted">
                    {formatearFecha(item.fecha)}
                    {item.km && ` o a los ${item.km.toLocaleString('es-AR')} km`}
                  </p>
                </div>
                <Badge tono={item.avisado_en ? 'ok' : 'neutro'}>
                  {item.avisado_en ? `Avisado el ${formatearFecha(item.avisado_en)}` : 'Pendiente'}
                </Badge>
                {puedeEditar && (
                  <Button
                    variante="fantasma"
                    className="!px-3 !py-2"
                    disabled={ocupado}
                    aria-label={`Quitar ${item.trabajo}`}
                    onClick={() => ejecutar(() => recordatoriosService.eliminar(vehiculoId, item.id, token))}
                  >
                    Quitar
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}
