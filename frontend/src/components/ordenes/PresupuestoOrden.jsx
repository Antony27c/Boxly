import { useCallback, useState } from 'react'
import DecidirPresupuesto from '@/components/presupuestos/DecidirPresupuesto'
import TrabajosPresupuesto from '@/components/presupuestos/TrabajosPresupuesto'
import Alert from '@/components/ui/Alert'
import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import Confirmacion from '@/components/ui/Confirmacion'
import Modal from '@/components/ui/Modal'
import Select from '@/components/ui/Select'
import { useAuth } from '@/context/AuthContext'
import { useToast } from '@/context/ToastContext'
import useRecurso from '@/hooks/useRecurso'
import { formatearFechaHora } from '@/lib/fechas'
import { ROLES_MOSTRADOR, tieneAcceso } from '@/routes/navegacion'
import { lineaACotizar } from '@/services/ordenes'
import { presupuestosService, resultadoPresupuesto } from '@/services/presupuestos'
import { pesos } from '@/utils/formato'
import { WhatsAppOrden } from './AccionesOrdenDetalle'

const MEDIOS = { portal: 'desde el portal', telefono: 'por teléfono', local: 'en el taller' }
const TEXTOS = { si: 'Acepta', no: 'No acepta', enviar: 'Guardar respuesta' }

function AnotarRespuesta({ presupuesto, onCerrar, onGuardar, guardando, error }) {
  const [medio, setMedio] = useState('telefono')
  return (
    <Modal
      abierto
      titulo="Anotar la respuesta del cliente"
      descripcion="Queda guardado quién la anotó y cuándo. Lo que no acepta sale de la orden."
      onCerrar={guardando ? () => {} : onCerrar}
    >
      <DecidirPresupuesto
        presupuesto={presupuesto}
        textos={TEXTOS}
        enviando={guardando}
        onResponder={(decisiones) => onGuardar({ decisiones, medio })}
      >
        <Select
          label="¿Cómo respondió?"
          value={medio}
          onChange={(evento) => setMedio(evento.target.value)}
          disabled={guardando}
          opciones={[
            { valor: 'telefono', texto: 'Por teléfono o mensaje' },
            { valor: 'local', texto: 'En persona, en el taller' },
          ]}
        />
        {error && <Alert>{error}</Alert>}
      </DecidirPresupuesto>
    </Modal>
  )
}

function Presupuesto({ orden, presupuesto, esMostrador, ocupado, onAccion }) {
  const resultado = resultadoPresupuesto(presupuesto)
  const abierto = presupuesto.estado === 'enviado'
  const sinMirar = !presupuesto.visto && Boolean(presupuesto.consulta || presupuesto.medio === 'portal')
  const total = presupuesto.total_aceptado ?? presupuesto.total
  return (
    <details
      open={abierto || sinMirar}
      className={`rounded-box border p-4 ${sinMirar ? 'border-amber' : 'border-graphite-700'}`}
    >
      <summary className="flex cursor-pointer flex-wrap items-center gap-2 text-sm">
        <span className="font-medium">Presupuesto {presupuesto.numero}</span>
        <Badge tono={resultado.tono}>{resultado.texto}</Badge>
        {total != null && <span className="ml-auto font-semibold">{pesos(total)}</span>}
      </summary>
      <div className="mt-3 space-y-3">
        <p className="text-xs text-muted">
          Enviado el {formatearFechaHora(presupuesto.enviado_en)}.
          {presupuesto.respondido_en &&
            ` Respondido ${MEDIOS[presupuesto.medio]} el ${formatearFechaHora(presupuesto.respondido_en)}${
              presupuesto.medio === 'portal' ? '' : `, lo anotó ${presupuesto.respondido_por_nombre}`
            }.`}
        </p>
        {presupuesto.consulta && (
          <Alert tipo={abierto ? 'warning' : 'info'}>El cliente preguntó: «{presupuesto.consulta}»</Alert>
        )}
        <TrabajosPresupuesto presupuesto={presupuesto} />
        {esMostrador && (abierto || sinMirar) && (
          <div className="flex flex-wrap justify-end gap-2">
            {sinMirar && (
              <Button variante="fantasma" disabled={ocupado} onClick={() => onAccion('visto', presupuesto)}>
                Ya lo vi
              </Button>
            )}
            {abierto && (
              <>
                <WhatsAppOrden orden={orden} presupuesto className="mr-auto" />
                <Button variante="fantasma" disabled={ocupado} onClick={() => onAccion('anular', presupuesto)}>
                  Anular
                </Button>
                <Button variante="secundario" disabled={ocupado} onClick={() => onAccion('anotar', presupuesto)}>
                  Anotar respuesta
                </Button>
              </>
            )}
          </div>
        )}
      </div>
    </details>
  )
}

/* Presupuestos de la orden: mandar los trabajos nuevos, ver qué contestó el cliente y
   anotar lo que dijo por teléfono. `lineas`: las de la orden, para saber si hay algo que
   presupuestar. `onCambio`: la respuesta puede sacar trabajos de la orden. */
export default function PresupuestoOrden({ orden, lineas, editable, onCambio }) {
  const { token, usuario } = useAuth()
  const { avisar } = useToast()
  const esMostrador = tieneAcceso(ROLES_MOSTRADOR, usuario?.rol)
  const [abierta, setAbierta] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')

  const cargar = useCallback((t) => presupuestosService.listar(orden.id, t), [orden.id])
  const { datos: presupuestos, error: errorCarga, recargar } = useRecurso(cargar)

  async function hacer(accion, mensaje) {
    setOcupado(true)
    setError('')
    try {
      await accion()
      setAbierta(null)
      if (mensaje) avisar(mensaje)
      await recargar()
      onCambio?.()
    } catch (problema) {
      setError(problema.message)
    } finally {
      setOcupado(false)
    }
  }

  function alElegir(tipo, presupuesto) {
    if (tipo === 'visto') {
      return hacer(() => presupuestosService.marcarVisto(orden.id, presupuesto.id, token))
    }
    setError('')
    setAbierta({ tipo, presupuesto })
  }

  function cerrar() {
    setAbierta(null)
    setError('')
  }

  if (errorCarga) {
    return (
      <div className="space-y-3 border-t border-graphite-700 pt-5">
        <Alert>{errorCarga}</Alert>
        <Button variante="secundario" onClick={recargar}>
          Reintentar
        </Button>
      </div>
    )
  }

  const nuevos = lineas.filter((linea) => !linea.presupuesto)
  const sinPrecio = nuevos.filter(lineaACotizar).length
  const esperando = (presupuestos ?? []).some((p) => p.estado === 'enviado')
  const puedeEnviar = esMostrador && editable && presupuestos && !esperando && nuevos.length > 0
  if (!puedeEnviar && !presupuestos?.length) return null

  return (
    <section className="space-y-3 border-t border-graphite-700 pt-5" aria-label="Presupuesto">
      <h3 className="text-sm font-semibold">Presupuesto</h3>
      {error && !abierta && <Alert>{error}</Alert>}

      {puedeEnviar && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="min-w-0 flex-1 text-sm text-muted">
            {sinPrecio > 0
              ? 'Poné el precio de todos los trabajos para mandárselo al cliente.'
              : `El cliente ve ${nuevos.length === 1 ? 'el trabajo' : `los ${nuevos.length} trabajos`} con precio y fotos, y responde desde su celular.`}
          </p>
          <Button
            disabled={sinPrecio > 0}
            cargando={ocupado}
            onClick={() =>
              hacer(() => presupuestosService.enviar(orden.id, token), 'Presupuesto enviado al cliente.')
            }
          >
            Enviar presupuesto
          </Button>
        </div>
      )}

      {(presupuestos ?? []).map((presupuesto) => (
        <Presupuesto
          key={`${presupuesto.id}-${presupuesto.estado}`}
          orden={orden}
          presupuesto={presupuesto}
          esMostrador={esMostrador}
          ocupado={ocupado}
          onAccion={alElegir}
        />
      ))}

      {abierta?.tipo === 'anotar' && (
        <AnotarRespuesta
          presupuesto={abierta.presupuesto}
          guardando={ocupado}
          error={error}
          onCerrar={cerrar}
          onGuardar={(datos) =>
            hacer(
              () => presupuestosService.anotarRespuesta(orden.id, abierta.presupuesto.id, datos, token),
              'Respuesta del cliente guardada.',
            )
          }
        />
      )}
      <Confirmacion
        abierto={abierta?.tipo === 'anular'}
        titulo="Anular el presupuesto"
        mensaje="El cliente ya no va a poder responderlo. Después podés cambiar los trabajos y mandar otro."
        error={error}
        procesando={ocupado}
        textoConfirmar="Anular presupuesto"
        onConfirmar={() =>
          hacer(() => presupuestosService.anular(orden.id, abierta.presupuesto.id, token), 'Presupuesto anulado.')
        }
        onCerrar={cerrar}
      />
    </section>
  )
}
