import { useCallback, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import BanderaCuadros from '@/components/ilustraciones/BanderaCuadros'
import Cono from '@/components/ilustraciones/Cono'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Loader from '@/components/ui/Loader'
import { useAuth } from '@/context/AuthContext'
import useRecurso from '@/hooks/useRecurso'
import useTaller from '@/hooks/useTaller'
import { formatearFechaHora } from '@/lib/fechas'
import { pagosService } from '@/services/portal'
import { pesos } from '@/utils/formato'

const ESTADOS = {
  aprobado: {
    titulo: '¡Pago aprobado!',
    texto: 'Recibimos tu pago. Ya podés pasar a retirar tu vehículo.',
    color: 'border-ok/50 bg-ok/10 text-ok',
    Ilustracion: BanderaCuadros,
    ilustracion: 'bandera',
  },
  rechazado: {
    titulo: 'El pago fue rechazado',
    texto: 'No se pudo completar el cobro. Podés intentarlo de nuevo con otro medio de pago.',
    color: 'border-danger/50 bg-danger/10 text-danger',
    Ilustracion: Cono,
    ilustracion: 'cono',
  },
  pendiente: {
    titulo: 'Pago pendiente',
    texto: 'Mercado Pago todavía está procesando el pago. Te avisamos apenas se acredite.',
    color: 'border-amber/50 bg-amber/10 text-amber-deep',
    icono: '…',
  },
  // Mercado Pago cobró pero el pago no se acreditó a la orden (ya estaba
  // pagada, se anuló el cobro o era un link viejo por otro monto).
  duplicado: {
    titulo: 'Recibimos el pago, pero no se aplicó a la orden',
    texto: 'El cobro de la orden ya estaba pagado o había cambiado. El taller lo revisa y te devuelve el dinero.',
    color: 'border-amber/50 bg-amber/10 text-amber-deep',
    icono: '!',
  },
}

// Por qué no se aplicó (pago.motivo_devolucion, lo manda el servidor).
const TEXTO_DEVOLUCION = {
  orden_pagada: 'La orden ya estaba pagada. El taller te devuelve el dinero.',
  cobro_anulado: 'El taller había anulado ese cobro. Te devuelve el dinero.',
  monto_distinto:
    'Pagaste un link de pago viejo: el taller había cambiado el monto del cobro. Te devuelve el dinero y podés pagar el cobro vigente desde tu portal.',
}

const SIN_LINK_DE_PAGO = 'Mercado Pago no devolvió el link de pago. Probá de nuevo en unos minutos.'

export default function ResultadoPago() {
  const { token } = useAuth()
  const { taller } = useTaller()
  // Si el taller no tiene cobro online (docs/Plataforma.md, P3) no se ofrece
  // reintentar el pago; sin dato del taller se conserva lo de siempre.
  const pagoOnline = taller?.pago_online !== false
  const [parametros] = useSearchParams()
  const pagoId = parametros.get('pago_id')
  const paymentId = parametros.get('payment_id') ?? parametros.get('collection_id')
  const [procesando, setProcesando] = useState(false)
  const [errorAccion, setErrorAccion] = useState('')
  const confirmacionHecha = useRef(null)

  const cargar = useCallback(
    (t) => {
      if (!pagoId) return Promise.reject(new Error('Falta el número de pago.'))
      if (paymentId && /^\d+$/.test(paymentId)) {
        const clave = `${pagoId}:${paymentId}`
        if (confirmacionHecha.current === clave) return pagosService.obtener(pagoId, t)
        confirmacionHecha.current = clave
        return pagosService.confirmar(pagoId, paymentId, t).catch((problema) => {
          if (confirmacionHecha.current === clave) confirmacionHecha.current = null
          throw problema
        })
      }
      return pagosService.obtener(pagoId, t)
    },
    [pagoId, paymentId],
  )
  const { datos: pago, cargando, error, recargar } = useRecurso(cargar)

  // `accion` devuelve true si navegó a Mercado Pago: el botón queda
  // deshabilitado para que un segundo clic no pida otro link.
  async function ejecutar(accion) {
    setProcesando(true)
    setErrorAccion('')
    let navega = false
    try {
      navega = (await accion()) === true
    } catch (problema) {
      setErrorAccion(problema.message)
    } finally {
      if (!navega) setProcesando(false)
    }
  }

  const simular = (estado) =>
    ejecutar(async () => {
      await pagosService.simular(pago.id, estado, token)
      await recargar()
    })

  const reintentar = () =>
    ejecutar(async () => {
      const { url_pago } = await pagosService.crear(pago.orden_id, token)
      if (!url_pago) throw new Error(SIN_LINK_DE_PAGO)
      window.location.assign(url_pago)
      return true
    })

  if (cargando && !pago) return <Loader texto="Confirmando el pago…" />

  const base = ESTADOS[pago?.estado] ?? ESTADOS.pendiente
  const textoDevolucion = pago?.estado === 'duplicado' && TEXTO_DEVOLUCION[pago.motivo_devolucion]
  const info = textoDevolucion ? { ...base, texto: textoDevolucion } : base
  const simulado = pago && !pago.preference_id

  return (
    <div className="mx-auto max-w-lg animate-bay-in">
      {error ? (
        <div className="space-y-4">
          <Alert>{error}</Alert>
          {/* Un corte de red al confirmar no deja el pago sin salida. */}
          {pagoId && (
            <Button variante="secundario" cargando={cargando} onClick={recargar}>
              Reintentar
            </Button>
          )}
          <Link to="/portal" className="block text-sm text-amber-texto hover:underline">
            Volver a mis órdenes
          </Link>
        </div>
      ) : (
        <div className="rounded-box border border-graphite-700 bg-graphite-800 p-8 text-center shadow-lift">
          <div
            className={`mx-auto flex h-16 w-16 items-center justify-center rounded-full border text-2xl font-bold ${info.color}`}
            aria-hidden="true"
            data-ilustracion={info.ilustracion}
          >
            {info.Ilustracion ? <info.Ilustracion className="h-10 w-10" /> : info.icono}
          </div>
          <h1 className="mt-5 text-2xl font-semibold tracking-tight">{info.titulo}</h1>
          <p className="mt-2 text-sm text-muted">{info.texto}</p>

          <dl className="mt-6 grid grid-cols-2 gap-3 rounded-box bg-graphite-900 p-4 text-left text-sm">
            <div>
              <dt className="text-muted">Monto</dt>
              <dd className="font-semibold">{pesos(pago.monto)}</dd>
            </div>
            <div>
              <dt className="text-muted">N.º de pago</dt>
              <dd className="font-mono">{pago.payment_id ?? pago.id}</dd>
            </div>
            {pago.fecha_pago && (
              <div className="col-span-2">
                <dt className="text-muted">Fecha</dt>
                <dd>{formatearFechaHora(pago.fecha_pago)}</dd>
              </div>
            )}
          </dl>

          {errorAccion && (
            <div className="mt-4 text-left">
              <Alert>{errorAccion}</Alert>
            </div>
          )}

          {import.meta.env.DEV && pago.estado === 'pendiente' && simulado && (
            <div className="mt-6 rounded-box border border-dashed border-graphite-500 p-4">
              <p className="text-xs text-muted">
                Modo prueba: sin Mercado Pago configurado, simulá el resultado del pago.
              </p>
              <div className="mt-3 flex justify-center gap-2">
                <Button cargando={procesando} onClick={() => simular('aprobado')}>
                  Simular aprobado
                </Button>
                <Button variante="secundario" disabled={procesando} onClick={() => simular('rechazado')}>
                  Simular rechazado
                </Button>
              </div>
            </div>
          )}

          <div className="mt-6 flex flex-wrap justify-center gap-2">
            {pago.estado === 'rechazado' &&
              (pagoOnline ? (
                <Button cargando={procesando} onClick={reintentar}>
                  Reintentar pago
                </Button>
              ) : (
                <span className="inline-flex items-center px-3 text-sm text-muted">
                  Pagás en el taller
                </span>
              ))}
            {pago.estado === 'pendiente' && !simulado && (
              <Button variante="secundario" cargando={cargando} onClick={recargar}>
                Actualizar estado
              </Button>
            )}
            <Link
              to="/portal"
              className="inline-flex items-center rounded-lg px-5 py-2.5 text-sm font-semibold text-muted transition-colors hover:bg-graphite-700 hover:text-ink"
            >
              Volver a mis órdenes
            </Link>
          </div>
        </div>
      )}
    </div>
  )
}
