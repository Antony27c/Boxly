import { useCallback, useState } from 'react'
import Alert from '@/components/ui/Alert'
import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import Icono from '@/components/ui/Icono'
import Modal from '@/components/ui/Modal'
import { useAuth } from '@/context/AuthContext'
import { useToast } from '@/context/ToastContext'
import useRecurso from '@/hooks/useRecurso'
import { etiquetaFuncion, funcionesDePlan } from '@/lib/funcionesPlan'
import { suscripcionService } from '@/services/suscripcion'
import { pesos } from '@/utils/formato'
import BajaPersonal from './BajaPersonal'
import CorreoMercadoPago from './CorreoMercadoPago'
import { demoSinPago, esDemo } from './finDemo'
import {
  AVISO_COBRO_NO_HABILITADO,
  AVISO_SIN_LINK_DE_PAGO,
  DIAS_DEMO,
  loQueSePierde,
  mensajeErrorPlan,
  PLAN_RECOMENDADO,
} from './planes'

const CLASE_TARJETA = 'rounded-box border border-graphite-600 bg-graphite-800 p-5'

// Lista de funciones de un plan (docs/Oferta.md), todas con el tilde de incluido.
export function ListaFunciones({ funciones, className = '' }) {
  if (funciones.length === 0) return null
  return (
    <ul className={`space-y-1.5 text-sm text-muted ${className}`}>
      {funciones.map((codigo) => (
        <li key={codigo} className="flex flex-wrap items-center gap-2">
          <Icono nombre="check" className="h-4 w-4 shrink-0 text-amber-texto" />
          <span>{etiquetaFuncion(codigo)}</span>
        </li>
      ))}
    </ul>
  )
}

/* Confirmación del plan elegido. Si el taller pierde algo (funciones que usa
   hoy o lugar para su personal), se lo lista antes de confirmar; si el
   personal no entra, no se puede confirmar hasta desactivar a alguien (se
   puede desde acá, aunque el taller esté en solo lectura o suspendido). */
function ConfirmarPlan({
  plan, suscripcion, demo, error, aviso, procesando, onConfirmar, onCerrar, onCambio,
  correoMp, onCorreoMp,
}) {
  const perdida = loQueSePierde(suscripcion, plan)
  const actual = plan.codigo === suscripcion?.plan?.codigo
  const precio = `El plan ${plan.nombre} cuesta ${pesos(plan.precio_mensual)} por mes.`
  return (
    <Modal abierto titulo={`${demo ? 'Seguir con' : 'Pasar a'} ${plan.nombre}`} onCerrar={procesando ? () => {} : onCerrar} ancho="max-w-md">
      <div className="space-y-4 text-sm">
        <p className="text-muted">
          {demo
            ? `${precio} ${
                demoSinPago(suscripcion)
                  ? 'Te llevamos a Mercado Pago para que autorices el débito automático. El primer pago se cobra al autorizarlo; si no lo autorizás, no se cobra nada y tu plan no cambia.'
                  : 'Rige desde tu próximo pago.'
              }`
            : actual
              ? `${precio} Seguís con tu plan actual y se cancela el cambio que tenías elegido.`
              : `${precio} Rige desde tu próximo pago: hasta entonces seguís con tu plan actual.`}
        </p>
        {perdida.hayPerdida && (
          <div className="rounded-box border border-amber/50 bg-amber/10 p-3">
            <p className="font-semibold text-ink">Con {plan.nombre} dejás de tener:</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
              {perdida.funciones.map((codigo) => (
                <li key={codigo}>{etiquetaFuncion(codigo)}</li>
              ))}
              {perdida.sobran > 0 && (
                <li>
                  Lugar para todo tu personal: tenés {suscripcion.personal_activo} personas activas y{' '}
                  {plan.nombre} permite hasta {plan.max_personal}. Desactivá a {perdida.sobran} antes
                  de cambiar.
                </li>
              )}
            </ul>
          </div>
        )}
        {perdida.sobran > 0 && <BajaPersonal onBaja={onCambio} />}
        {demoSinPago(suscripcion) && (
          <CorreoMercadoPago value={correoMp} onChange={onCorreoMp} disabled={procesando} />
        )}
        {error && <Alert>{error}</Alert>}
        {aviso && <Alert tipo="warning">{aviso}</Alert>}
      </div>
      <div className="mt-6 flex justify-end gap-2">
        <Button variante="fantasma" onClick={onCerrar} disabled={procesando}>
          Cancelar
        </Button>
        <Button onClick={onConfirmar} cargando={procesando} disabled={perdida.sobran > 0}>
          {demo ? `Seguir con ${plan.nombre}` : actual ? 'Seguir con este plan' : 'Cambiar plan'}
        </Button>
      </div>
    </Modal>
  )
}

/* Tarjetas de los planes y su elección. Box Plus va "Recomendado". Con una demo
   (de Box Plus), Box Plus queda preseleccionado y destacado con "Seguí con Box Plus", y el
   resto como opción secundaria; elegir un plan en la demo activa el cobro. */
export default function ElegirPlan({ suscripcion, onCambio, antesDeIrAPagar, correoMp, onCorreoMp }) {
  const { token } = useAuth()
  const { avisar } = useToast()
  const cargarPlanes = useCallback((t) => suscripcionService.planes(t), [])
  const { datos: planes } = useRecurso(cargarPlanes)

  const [aConfirmar, setAConfirmar] = useState(null)
  const [procesando, setProcesando] = useState(false)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')

  const demo = esDemo(suscripcion)
  const planActual = suscripcion?.plan?.codigo
  // El plan elegido rige con el próximo pago; hasta entonces sigue el actual.
  const planProximo = suscripcion?.plan_proximo?.codigo
  const planElegido = planProximo ?? planActual

  async function irAPagar() {
    if (suscripcion?.cobro_automatico) return false
    antesDeIrAPagar?.()
    const { init_point } = await suscripcionService.activarCobro(token, correoMp)
    if (!init_point) throw new Error(AVISO_SIN_LINK_DE_PAGO)
    window.location.assign(init_point)
    return true
  }

  async function elegir(plan) {
    setProcesando(true)
    setError('')
    setAviso('')
    let cambio = false
    // Yendo a Mercado Pago el botón queda deshabilitado: un segundo clic
    // mientras navega pedía otra preapproval.
    let yendoAPagar = false
    try {
      if (plan.codigo !== planElegido) {
        await suscripcionService.cambiarPlan(plan.codigo, token)
        cambio = true
      }
      if (demo && (await irAPagar())) {
        yendoAPagar = true
        return
      }
      avisar('Plan actualizado.')
      setAConfirmar(null)
      await onCambio?.()
    } catch (problema) {
      if (problema?.status === 503) setAviso(AVISO_COBRO_NO_HABILITADO)
      else setError(cambio ? problema.message : mensajeErrorPlan(problema, plan, suscripcion))
      if (cambio) onCambio?.()
    } finally {
      if (!yendoAPagar) setProcesando(false)
    }
  }

  function abrir(plan) {
    setError('')
    setAviso('')
    setAConfirmar(plan)
  }

  const lista = planes ?? []
  return (
    <>
      <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {lista.map((plan) => {
          const actual = plan.codigo === planActual
          const proximo = plan.codigo === planProximo
          const recomendado = plan.codigo === PLAN_RECOMENDADO
          const destacado = demo && recomendado
          return (
            <div
              key={plan.codigo}
              aria-current={destacado ? 'true' : undefined}
              className={`${CLASE_TARJETA} flex flex-col ${
                destacado
                  ? 'border-amber bg-amber/5 ring-2 ring-amber/40 sm:order-first'
                  : actual && !demo
                    ? 'border-amber/60'
                    : ''
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-semibold text-ink">{plan.nombre}</h3>
                <div className="flex flex-wrap gap-1.5">
                  {recomendado && <Badge tono="ambar">Recomendado</Badge>}
                  {actual && !demo && <Badge tono="ok">Plan actual</Badge>}
                  {proximo && (
                    <Badge tono="neutro">
                      {demoSinPago(suscripcion) ? 'Falta autorizar el pago' : 'Desde tu próximo pago'}
                    </Badge>
                  )}
                </div>
              </div>
              <p className="mt-2 text-2xl font-bold text-ink">
                {pesos(plan.precio_mensual)}
                <span className="text-sm font-normal text-muted">/mes</span>
              </p>
              <p className="mt-1 text-sm text-muted">
                {plan.max_personal ? `Hasta ${plan.max_personal} del personal` : 'Personal sin límite'}
              </p>
              <ListaFunciones funciones={funcionesDePlan(plan)} className="mt-3 flex-1" />
              {destacado ? (
                <div className="mt-4">
                  <Button
                    className="w-full"
                    disabled={procesando}
                    onClick={() => abrir(plan)}
                  >
                    Seguí con {plan.nombre}
                  </Button>
                  <p className="mt-2 text-center text-sm text-muted">
                    Mantené todo lo que usaste estos {DIAS_DEMO} días
                  </p>
                </div>
              ) : demo ? (
                <Button variante="secundario" className="mt-4" disabled={procesando} onClick={() => abrir(plan)}>
                  Elegir {plan.nombre}
                </Button>
              ) : (
                plan.codigo !== planElegido && (
                  <Button variante="secundario" className="mt-4" onClick={() => abrir(plan)}>
                    {actual ? 'Seguir con este plan' : 'Pasar a este plan'}
                  </Button>
                )
              )}
            </div>
          )
        })}
      </div>
      {aConfirmar && (
        <ConfirmarPlan
          plan={aConfirmar}
          suscripcion={suscripcion}
          demo={demo}
          error={error}
          aviso={aviso}
          procesando={procesando}
          onConfirmar={() => elegir(aConfirmar)}
          onCerrar={() => setAConfirmar(null)}
          onCambio={onCambio}
          correoMp={correoMp}
          onCorreoMp={onCorreoMp}
        />
      )}
    </>
  )
}
