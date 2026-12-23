import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import logo from '@/assets/logo-boxly.png'
import Icono from '@/components/ui/Icono'
import Patente from '@/components/ui/Patente'
import useAnimarLista from '@/hooks/useAnimarLista'
import { prefiereMenosMovimiento } from '@/lib/movimiento'
import '@/styles/taller-en-vivo.css'

const ETAPAS = [
  { nombre: 'Ingresado', aviso: 'Recibimos tu auto', detalle: 'Ya abrimos la orden de trabajo.' },
  { nombre: 'En diagnóstico', aviso: 'Lo estamos revisando', detalle: 'El mecánico ya está con tu auto.' },
  { nombre: 'Listo', aviso: 'Tu auto está listo', detalle: 'Ya podés pasar a retirarlo.' },
]
const ULTIMA = ETAPAS.length - 1

// Autos, patentes y personas ficticios, los mismos que el resto de la landing.
const AUTOS = [
  { id: 'cronos', auto: 'Fiat Cronos', patente: 'AB 123 CD', trabajo: 'Frenos', mecanico: 'Leo', cliente: 'Juan', etapa: 0 },
  { id: 'gol', auto: 'VW Gol', patente: 'AC 456 EF', trabajo: 'Service', mecanico: 'Nico', cliente: 'Ana', etapa: 0 },
  { id: 'peugeot', auto: 'Peugeot 208', patente: 'AD 789 GH', trabajo: 'Embrague', mecanico: 'Leo', cliente: 'Marta', etapa: 1 },
  { id: 'hilux', auto: 'Toyota Hilux', patente: 'AF 321 JK', trabajo: 'Service', mecanico: 'Nico', cliente: 'Raúl', etapa: 2 },
]
const INICIAL = { autos: AUTOS, actual: 'cronos', movimientos: 0 }
const ESPERA_PRIMER_AVANCE = 1600

// El auto que avanza queda primero en su etapa nueva, como el movimiento más reciente.
function avanzar(estado, id) {
  const auto = estado.autos.find((item) => item.id === id)
  if (!auto || auto.etapa === ULTIMA) return estado
  return {
    autos: [{ ...auto, etapa: auto.etapa + 1 }, ...estado.autos.filter((item) => item.id !== id)],
    actual: id,
    movimientos: estado.movimientos + 1,
  }
}

/**
 * Demo de la portada: el tablero del taller y el celular del cliente. Al avanzar un
 * auto, su fila pasa a la etapa siguiente y el aviso llega al celular de su dueño.
 * La primera vez el Cronos avanza solo, para mostrar cómo funciona; si la persona
 * toca algo antes, no.
 */
export default function TallerEnVivo() {
  const [estado, setEstado] = useState(INICIAL)
  const [anuncio, setAnuncio] = useState('')
  const [enfocar, setEnfocar] = useState(null)
  const seccion = useRef(null)
  const tocada = useRef(false)
  const lista = useAnimarLista({ duracion: 460 })

  const actual = estado.autos.find((auto) => auto.id === estado.actual)
  const etapaActual = ETAPAS[actual.etapa]

  useEffect(() => {
    if (!window.IntersectionObserver) return undefined
    let espera
    const observador = new IntersectionObserver(([entrada]) => {
      clearTimeout(espera)
      if (!entrada.isIntersecting) return
      espera = setTimeout(() => {
        observador.disconnect()
        if (!tocada.current && !prefiereMenosMovimiento()) setEstado((previo) => avanzar(previo, 'cronos'))
      }, ESPERA_PRIMER_AVANCE)
    }, { threshold: 0.6 })
    observador.observe(seccion.current)
    return () => {
      clearTimeout(espera)
      observador.disconnect()
    }
  }, [])

  // Al reordenar la lista el navegador suelta el foco: vuelve al auto que se movió o,
  // si ya no tiene botón, a "Reiniciar".
  useLayoutEffect(() => {
    if (!enfocar) return
    const destino = seccion.current.querySelector(`[data-avanzar="${enfocar.id}"]`)
      ?? seccion.current.querySelector('[data-reiniciar]')
    destino?.focus({ preventScroll: true })
  }, [enfocar])

  function alAvanzar(auto) {
    tocada.current = true
    const siguiente = ETAPAS[auto.etapa + 1]
    setEstado((previo) => avanzar(previo, auto.id))
    setAnuncio(`${auto.auto} pasó a ${siguiente.nombre}. Aviso a ${auto.cliente}: ${siguiente.aviso}.`)
    setEnfocar({ id: auto.id })
  }

  function reiniciar() {
    setEstado(INICIAL)
    setAnuncio('Ejemplo reiniciado.')
    setEnfocar({ id: 'cronos' })
  }

  return (
    <section
      ref={seccion}
      className="taller-vivo"
      aria-label="Demostración: el tablero del taller y el celular del cliente"
      onPointerDown={() => { tocada.current = true }}
      onFocus={() => { tocada.current = true }}
    >
      <div className="taller-vivo-tablero">
        <div className="taller-vivo-barra">
          <p className="taller-vivo-titulo">Órdenes de hoy</p>
          <p>{AUTOS.length} autos</p>
        </div>

        <ul ref={lista} className="taller-vivo-lista">
          {ETAPAS.flatMap((etapa, indice) => {
            const autos = estado.autos.filter((auto) => auto.etapa === indice)
            return [
              <li key={etapa.nombre} className="taller-vivo-etapa" data-etapa={indice}>
                <span>{etapa.nombre}</span>
                <span key={autos.length} className="taller-vivo-cantidad">{autos.length}</span>
              </li>,
              ...autos.map((auto) => (
                <li key={auto.id} className="taller-vivo-auto" data-actual={auto.id === estado.actual} data-auto={auto.id}>
                  <Patente valor={auto.patente} tamano="sm" />
                  <span className="taller-vivo-datos">
                    <strong>{auto.auto}</strong>
                    <span>{auto.trabajo}, {auto.mecanico}</span>
                  </span>
                  {indice < ULTIMA ? (
                    <button
                      type="button"
                      data-avanzar={auto.id}
                      aria-label={`Avanzar ${auto.auto} a ${ETAPAS[indice + 1].nombre}`}
                      onClick={() => alAvanzar(auto)}
                    >
                      Avanzar
                    </button>
                  ) : (
                    <span className="taller-vivo-avisado"><Icono nombre="check" className="h-3.5 w-3.5" /> Avisado</span>
                  )}
                </li>
              )),
            ]
          })}
        </ul>

        <div className="taller-vivo-pie">
          <p>Tocá Avanzar y mirá el celular del cliente.</p>
          <button type="button" data-reiniciar disabled={estado.movimientos === 0} onClick={reiniciar}>
            Reiniciar
          </button>
        </div>
      </div>

      {/* El celular repite en imagen lo que anuncia el estado de abajo. */}
      <div className="taller-vivo-celular" aria-hidden="true">
        <div key={estado.movimientos} className="taller-vivo-equipo" data-vibra={estado.movimientos > 0}>
          <div className="taller-vivo-pantalla">
            <div className="taller-vivo-isla" />
            <div className="taller-vivo-aviso">
              <img src={logo} alt="" width="22" height="22" />
              <div>
                <p><strong>Boxly</strong> <span>ahora</span></p>
                <p>{etapaActual.aviso}</p>
              </div>
            </div>
            <div className="taller-vivo-portal">
              <p className="taller-vivo-saludo">Hola, {actual.cliente}</p>
              <p className="taller-vivo-coche">{actual.auto}</p>
              <Patente valor={actual.patente} tamano="sm" />
              <ol className="taller-vivo-ruta" style={{ '--avance': actual.etapa / ULTIMA, '--previo': Math.max(0, actual.etapa - (estado.movimientos > 0 ? 1 : 0)) / ULTIMA }}>
                {ETAPAS.map((etapa, indice) => (
                  <li key={etapa.nombre} data-hecha={indice <= actual.etapa} data-actual={indice === actual.etapa}>
                    {indice <= actual.etapa && <Icono nombre="check" className="h-2.5 w-2.5" />}
                  </li>
                ))}
              </ol>
              <p className="taller-vivo-estado" data-lista={actual.etapa === ULTIMA}>{etapaActual.nombre}</p>
              <p className="taller-vivo-detalle">{etapaActual.detalle}</p>
            </div>
          </div>
        </div>
      </div>

      <p role="status" className="sr-only">{anuncio}</p>
    </section>
  )
}
