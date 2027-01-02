import { useState } from 'react'
import DecidirPresupuesto from '@/components/presupuestos/DecidirPresupuesto'
import TrabajosPresupuesto from '@/components/presupuestos/TrabajosPresupuesto'
import Alert from '@/components/ui/Alert'
import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import Confirmacion from '@/components/ui/Confirmacion'
import Textarea from '@/components/ui/Textarea'
import { useAuth } from '@/context/AuthContext'
import { formatearFecha } from '@/lib/fechas'
import { presupuestosService, resultadoPresupuesto } from '@/services/presupuestos'
import { pesos } from '@/utils/formato'

const TEXTOS = { si: 'Acepto', no: 'No acepto', enviar: 'Enviar mi respuesta' }

function resumen(presupuesto, decisiones) {
  const aceptados = decisiones.filter((decision) => decision.acepta).map((decision) => decision.item_id)
  if (aceptados.length === 0) return 'El taller no va a hacer ninguno de estos trabajos.'
  const total = presupuesto.items
    .filter((item) => aceptados.includes(item.id))
    .reduce((suma, item) => suma + Number(item.subtotal), 0)
  const cuantos =
    aceptados.length === presupuesto.items.length
      ? 'todos los trabajos'
      : `${aceptados.length} de ${presupuesto.items.length} trabajos`
  return `Aceptás ${cuantos} por ${pesos(total)}. Después de enviarlo no se puede cambiar desde acá.`
}

function PorResponder({ presupuesto, onCambio }) {
  const { token } = useAuth()
  const [decisiones, setDecisiones] = useState(null)
  const [duda, setDuda] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')

  async function mandar(accion) {
    setEnviando(true)
    setError('')
    try {
      await accion()
      setDecisiones(null)
      setDuda(null)
      await onCambio()
    } catch (problema) {
      setError(problema.message)
    } finally {
      setEnviando(false)
    }
  }

  const responder = () =>
    mandar(() => presupuestosService.responder(presupuesto.orden_id, presupuesto.id, decisiones, token))
  const consultar = (evento) => {
    evento.preventDefault()
    mandar(() => presupuestosService.consultar(presupuesto.orden_id, presupuesto.id, duda, token))
  }

  return (
    <section
      aria-labelledby={`presupuesto-${presupuesto.id}`}
      className="rounded-box border-2 border-amber bg-graphite-800 p-5"
    >
      <h2 id={`presupuesto-${presupuesto.id}`} className="text-lg font-semibold">
        Tu presupuesto espera respuesta
      </h2>
      <p className="mb-4 mt-1 text-sm text-muted">
        {presupuesto.por_partes && presupuesto.items.length > 1
          ? 'El taller encontró esto en tu auto. Elegí qué trabajos querés que haga.'
          : 'El taller encontró esto en tu auto. Decile si querés que lo haga.'}
      </p>

      <DecidirPresupuesto
        presupuesto={presupuesto}
        textos={TEXTOS}
        enviando={enviando}
        onResponder={setDecisiones}
      >
        {error && !decisiones && <Alert>{error}</Alert>}
        {presupuesto.consulta && (
          <Alert tipo="info">
            Le preguntaste al taller: «{presupuesto.consulta}». El presupuesto sigue abierto para que lo
            respondas.
          </Alert>
        )}
        {duda === null ? (
          <Button
            variante="fantasma"
            className="w-full sm:w-auto"
            onClick={() => setDuda('')}
            disabled={enviando}
          >
            Tengo una duda
          </Button>
        ) : (
          <form onSubmit={consultar} className="space-y-3">
            <Textarea
              label="¿Qué querés preguntar?"
              value={duda}
              maxLength={500}
              onChange={(evento) => setDuda(evento.target.value)}
              disabled={enviando}
              ayuda="Le llega al taller, que se comunica con vos."
            />
            <div className="flex justify-end gap-2">
              <Button type="button" variante="fantasma" onClick={() => setDuda(null)} disabled={enviando}>
                Cancelar
              </Button>
              <Button type="submit" variante="secundario" cargando={enviando} disabled={duda.trim().length < 3}>
                Enviar pregunta
              </Button>
            </div>
          </form>
        )}
      </DecidirPresupuesto>

      <Confirmacion
        abierto={Boolean(decisiones)}
        titulo="Confirmá tu respuesta"
        mensaje={decisiones ? resumen(presupuesto, decisiones) : ''}
        error={error}
        procesando={enviando}
        textoConfirmar="Sí, enviar"
        peligrosa={false}
        onConfirmar={responder}
        onCerrar={() => {
          setDecisiones(null)
          setError('')
        }}
      />
    </section>
  )
}

function Respondido({ presupuesto }) {
  const resultado = resultadoPresupuesto(presupuesto)
  return (
    <details className="rounded-box border border-graphite-700 bg-graphite-800 p-5">
      <summary className="flex cursor-pointer flex-wrap items-center gap-2 text-sm">
        <span className="font-semibold">Presupuesto {presupuesto.numero}</span>
        <Badge tono={resultado.tono}>{resultado.texto}</Badge>
        <span className="text-muted">
          {formatearFecha(presupuesto.respondido_en)}
          {presupuesto.medio !== 'portal' && ', lo anotó el taller'}
        </span>
        <span className="ml-auto font-semibold">{pesos(presupuesto.total_aceptado)}</span>
      </summary>
      <div className="mt-4">
        <TrabajosPresupuesto presupuesto={presupuesto} />
      </div>
    </details>
  )
}

/* Presupuestos de la orden en el portal: el que espera respuesta, destacado, y los
   ya respondidos, plegados. */
export default function PresupuestoPortal({ presupuestos = [], onCambio }) {
  return presupuestos.map((presupuesto) =>
    presupuesto.estado === 'enviado' ? (
      <PorResponder key={presupuesto.id} presupuesto={presupuesto} onCambio={onCambio} />
    ) : (
      <Respondido key={presupuesto.id} presupuesto={presupuesto} />
    ),
  )
}
