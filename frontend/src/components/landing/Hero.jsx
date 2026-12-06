import { useLayoutEffect, useRef, useState } from 'react'
import TallerLogin from '@/components/ilustraciones/TallerLogin'
import Icono from '@/components/ui/Icono'
import '@/styles/demo-orden.css'

export default function Hero({ pausada, alternarPausa }) {
  return (
    <section id="inicio" data-animar-en-vista className="landing-seccion landing-seccion--hero">
      <div className="landing-caja grid items-center gap-8 lg:grid-cols-[1.05fr_1fr] lg:gap-12">
        <div className="portada-mensaje">
          <p className="landing-chip">Sistema de gestión para talleres mecánicos</p>
          <h1 className="mt-5 text-4xl font-bold leading-[1.06] tracking-tight text-ink sm:text-5xl lg:text-[3.4rem]">
            Todo el taller, de la recepción <span className="portada-entrega">a la entrega.</span>
          </h1>
          <p className="landing-bajada mt-5 text-lg">
            Con Boxly, tu equipo ve qué auto entra hoy, qué hay que reparar y
            cuándo está listo para entregar. Tu cliente sigue el avance desde el celular.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <a href="#contacto" className="landing-boton">
              Pedí una demo
              <Icono nombre="flecha" className="h-4 w-4" />
            </a>
            <a href="#recorrido" className="landing-boton landing-boton--secundario">
              Ver cómo funciona
            </a>
          </div>
          <p className="mt-3 text-sm text-muted">
            14 días del plan Pro, previa aprobación.
          </p>
        </div>
        <Estacion pausada={pausada} alternarPausa={alternarPausa} />
      </div>
    </section>
  )
}

// Un único recorrido reversible conserva la posición cuando se cambia de etapa
// o se pausa el elevador a mitad de camino.
function useElevador(elevado, pausada) {
  const escena = useRef(null)
  const mando = useRef(null)

  useLayoutEffect(() => {
    const cabina = escena.current
    const carga = cabina.querySelector('.taller-elevador-carga')
    if (!carga.animate) return

    const duracion = 1800
    const motor = carga.animate(
      [{ transform: 'translateY(62px)' }, { transform: 'translateY(0px)' }],
      { duration: duracion, easing: 'cubic-bezier(.42,0,.35,1)', fill: 'both' },
    )
    motor.pause()
    motor.currentTime = 0

    let subir = true
    let detenido = false
    let visible = !window.IntersectionObserver
    const preferencia = window.matchMedia?.('(prefers-reduced-motion: reduce)')

    function sincronizar() {
      const destino = subir ? duracion : 0
      if (preferencia?.matches || document.documentElement.classList.contains('reducir-movimiento')) {
        motor.pause()
        motor.currentTime = destino
      } else if (detenido || !visible || document.hidden || motor.currentTime === destino) {
        motor.pause()
      } else {
        motor.playbackRate = subir ? 1 : -1
        motor.play()
      }
    }

    const observador = window.IntersectionObserver && new IntersectionObserver(([entrada]) => {
      visible = entrada.isIntersecting && entrada.intersectionRatio > 0
      sincronizar()
    }, { rootMargin: '-64px 0px 0px', threshold: [0, 0.001] })
    observador?.observe(cabina)
    const cambiosDePreferencia = new MutationObserver(sincronizar)
    cambiosDePreferencia.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
    preferencia?.addEventListener('change', sincronizar)
    document.addEventListener('visibilitychange', sincronizar)
    mando.current = (nuevoDestino, nuevaPausa) => {
      subir = nuevoDestino
      detenido = nuevaPausa
      sincronizar()
    }

    return () => {
      mando.current = null
      motor.cancel()
      observador?.disconnect()
      cambiosDePreferencia.disconnect()
      preferencia?.removeEventListener('change', sincronizar)
      document.removeEventListener('visibilitychange', sincronizar)
    }
  }, [])

  useLayoutEffect(() => {
    mando.current?.(elevado, pausada)
  }, [elevado, pausada])

  return escena
}

const ETAPAS = [
  {
    id: 'ingresado', nombre: 'Ingresado',
    parte: 'Recepción registró el ruido al frenar.',
    aviso: 'Recibimos tu auto', detalle: 'Ya abrimos la orden de trabajo.',
  },
  {
    id: 'diagnostico', nombre: 'En diagnóstico',
    parte: 'El mecánico revisa los frenos delanteros.',
    aviso: 'Tu auto está en diagnóstico', detalle: 'El taller está revisando el vehículo.',
  },
  {
    id: 'listo', nombre: 'Listo',
    parte: 'Pastillas cambiadas. Frenos verificados.',
    aviso: 'Tu auto está listo', detalle: 'Ya podés pasar a retirarlo.',
  },
]

function Estacion({ pausada, alternarPausa }) {
  const [posicion, setPosicion] = useState(1)
  const etapa = ETAPAS[posicion]
  const lista = etapa.id === 'listo'
  const escena = useElevador(etapa.id === 'diagnostico', pausada)

  return (
    <section
      className="hero-estacion"
      data-etapa={etapa.id}
      data-animar-en-vista
      aria-label="Demostración de una orden de trabajo"
    >
      <div className="demo-orden-hoja">
        <div className="demo-orden-cabecera">
          <div>
            <p className="demo-orden-rotulo">Orden de ejemplo</p>
            <p className="demo-orden-titulo">Cambio de pastillas</p>
          </div>
          <p className="demo-orden-vehiculo">Fiat Cronos <span>· AB 123 CD</span></p>
        </div>

        <ol className="demo-orden-etapas" aria-label="Etapas de la orden">
          {ETAPAS.map((opcion, indice) => (
            <li key={opcion.id} aria-current={indice === posicion ? 'step' : undefined}>
              <button
                type="button"
                aria-pressed={indice === posicion}
                onClick={() => setPosicion(indice)}
              >
                <span className="demo-orden-indicador" aria-hidden="true">
                  {indice < posicion && <Icono nombre="check" className="h-2.5 w-2.5" />}
                </span>
                {opcion.nombre}
              </button>
            </li>
          ))}
        </ol>

        <div className="demo-orden-entrega">
          <div>
            <p className="demo-orden-rotulo">Parte de trabajo</p>
            <p className="demo-orden-parte">{etapa.parte}</p>
            <button
              type="button"
              className="demo-orden-accion"
              onClick={() => setPosicion(lista ? 1 : 2)}
            >
              {lista ? 'Reiniciar ejemplo' : 'Marcar como listo'}
            </button>
          </div>
          <div className="demo-orden-envio" aria-hidden="true">
            <i key={etapa.id} />
          </div>
          <div className="demo-orden-celular">
            <p className="demo-orden-portal">Portal del cliente</p>
            <div role="status" aria-atomic="true">
              <span className="sr-only">Portal del cliente. </span>
              <div key={etapa.id} className="demo-orden-aviso">
                <p>{etapa.aviso}</p>
                <p>{etapa.detalle}</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="demo-orden-taller" ref={escena}>
        <TallerLogin className="demo-orden-elevador" detallado />
        <button
          type="button"
          className="landing-escena-control demo-orden-pausa"
          aria-label="Pausar las animaciones del taller"
          aria-pressed={pausada}
          onClick={alternarPausa}
          title={pausada ? 'Reanudar animaciones' : 'Pausar animaciones'}
        >
          <svg aria-hidden="true" viewBox="0 0 16 16" width="14" height="14" fill="currentColor">
            {pausada ? <path d="M4 2.5 13 8l-9 5.5z" /> : <path d="M3.5 3h3v10h-3zm6 0h3v10h-3z" />}
          </svg>
        </button>
      </div>
    </section>
  )
}
