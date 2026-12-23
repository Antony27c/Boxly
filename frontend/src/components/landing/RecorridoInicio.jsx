import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import frenos from '@/assets/taller/revision-frenos.jpg'
import useEtapaPorScroll from './useEtapaPorScroll'
import '@/styles/recorrido-inicio.css'

const ESCENAS = [
  {
    id: 'recepcion',
    rol: 'Recepción',
    titulo: 'Recepción abre la orden',
    texto: 'Busca el auto por la patente, registra el trabajo y asigna al mecánico. El Cronos ya tiene su orden.',
    documento: 'Ficha de ingreso',
    estado: 'Ingresado',
  },
  {
    id: 'mecanico',
    rol: 'Mecánico',
    titulo: 'El mecánico registra la reparación',
    texto: 'Carga el cambio de pastillas, el repuesto y una foto del trabajo. Recepción completa la cotización en la misma orden.',
    documento: 'Inspección de frenos',
    estado: 'En diagnóstico',
  },
  {
    id: 'cliente',
    rol: 'Cliente',
    titulo: 'El cliente sabe cuándo retirarlo',
    texto: 'Recibe un correo cuando está Listo y consulta las fotos en su portal. El taller registra el pago, entrega el auto y conserva el historial.',
    documento: 'Aviso al cliente',
    estado: 'Listo',
  },
]

const PUNTO_INICIAL = { x: 0.34, y: 0.6 }
const AUMENTO = 2
const limitar = (valor, minimo, maximo) => Math.min(maximo, Math.max(minimo, valor))

// La lupa usa otra copia de la misma foto y el mismo recorte, al doble de tamaño.
// Moverla cambia qué píxeles amplifica; no es una luz dibujada sobre la imagen.
function FotoInspeccion({ activa }) {
  const foto = useRef(null)
  const punto = useRef({ ...PUNTO_INICIAL })

  const dibujarLupa = useCallback(() => {
    const elemento = foto.current
    if (!elemento) return
    const { width, height } = elemento.getBoundingClientRect()
    if (!width || !height) return
    const diametro = Math.min(164, width * 0.43, height * 0.75)
    const radioInterior = diametro / 2 - 2
    // La lente no muestra bordes vacíos al apuntar a una esquina de la foto.
    punto.current = {
      x: limitar(punto.current.x, radioInterior / (width * AUMENTO), 1 - radioInterior / (width * AUMENTO)),
      y: limitar(punto.current.y, radioInterior / (height * AUMENTO), 1 - radioInterior / (height * AUMENTO)),
    }
    const izquierda = limitar(punto.current.x * width - diametro / 2, 4, width - diametro - 4)
    const arriba = limitar(punto.current.y * height - diametro / 2, 4, height - diametro - 4)
    const variables = {
      '--lupa-tamano': `${diametro}px`,
      '--lupa-izquierda': `${izquierda}px`,
      '--lupa-arriba': `${arriba}px`,
      '--detalle-ancho': `${width * AUMENTO}px`,
      '--detalle-alto': `${height * AUMENTO}px`,
      '--detalle-izquierda': `${radioInterior - punto.current.x * width * AUMENTO}px`,
      '--detalle-arriba': `${radioInterior - punto.current.y * height * AUMENTO}px`,
    }
    Object.entries(variables).forEach(([nombre, valor]) => elemento.style.setProperty(nombre, valor))
  }, [])

  useLayoutEffect(() => {
    const elemento = foto.current
    dibujarLupa()
    if (typeof ResizeObserver !== 'undefined') {
      const observador = new ResizeObserver(dibujarLupa)
      observador.observe(elemento)
      return () => observador.disconnect()
    }
    window.addEventListener('resize', dibujarLupa)
    return () => window.removeEventListener('resize', dibujarLupa)
  }, [activa, dibujarLupa])

  function apuntar(evento) {
    if (!activa) return
    const { left, top, width, height } = evento.currentTarget.getBoundingClientRect()
    if (!width || !height) return
    punto.current = {
      x: limitar((evento.clientX - left) / width, 0, 1),
      y: limitar((evento.clientY - top) / height, 0, 1),
    }
    dibujarLupa()
  }

  function moverConTeclado(evento) {
    if (!activa || evento.ctrlKey || evento.metaKey || evento.altKey) return
    const movimientos = { ArrowLeft: [-0.05, 0], ArrowRight: [0.05, 0], ArrowUp: [0, -0.05], ArrowDown: [0, 0.05] }
    const movimiento = movimientos[evento.key]
    if (evento.key === 'Home') punto.current = { ...PUNTO_INICIAL }
    else if (movimiento) {
      punto.current = {
        x: limitar(punto.current.x + movimiento[0], 0, 1),
        y: limitar(punto.current.y + movimiento[1], 0, 1),
      }
    } else return
    evento.preventDefault()
    dibujarLupa()
  }

  return (
    <div className="recorrido-optica">
      <div
        ref={foto}
        className="recorrido-optica-foto"
        role={activa ? 'group' : undefined}
        aria-label={activa ? 'Foto de frenos con lupa de dos aumentos' : undefined}
        aria-describedby={activa ? 'recorrido-ayuda-lupa' : undefined}
        aria-keyshortcuts={activa ? 'ArrowLeft ArrowRight ArrowUp ArrowDown Home' : undefined}
        tabIndex={activa ? 0 : undefined}
        onPointerDown={apuntar}
        onPointerMove={(evento) => { if (evento.pointerType !== 'touch') apuntar(evento) }}
        onKeyDown={moverConTeclado}
        onFocus={dibujarLupa}
      >
        <img
          className="recorrido-optica-original"
          src={frenos}
          alt="Un mecánico revisa el disco y la pinza de freno de un auto."
          width="1280"
          height="853"
          loading="lazy"
          decoding="async"
          draggable="false"
        />
        {/* Queda montada en todas las etapas: así entra y sale con una transición. */}
        <span className="recorrido-lupa" aria-hidden="true">
          <img src={frenos} alt="" width="1280" height="853" draggable="false" />
          <span className="recorrido-lupa-mira" />
        </span>
        <span className="recorrido-optica-aumento" aria-hidden="true">Lupa ×2</span>
      </div>
    </div>
  )
}

const DOCUMENTOS = {
  recepcion: (
    <>
      <p className="recorrido-documento-tipo">Ingreso al taller</p>
      <dl className="recorrido-ingreso-datos">
        <div>
          <dt>Motivo de la visita</dt>
          <dd>Ruido al frenar</dd>
        </div>
        <div>
          <dt>Trabajo a revisar</dt>
          <dd>Cambio de pastillas delanteras</dd>
        </div>
        <div>
          <dt>Próximo paso</dt>
          <dd>Diagnóstico del mecánico</dd>
        </div>
      </dl>
    </>
  ),
  mecanico: (
    <>
      <p id="recorrido-ayuda-lupa" className="recorrido-lupa-ayuda">
        Mové el mouse o tocá la foto para ampliar. Con el teclado, usá las flechas.
        Inicio vuelve al disco.
      </p>
      <p className="recorrido-documento-rotulo">En la misma orden</p>
      <strong>Trabajo, repuesto y foto.</strong>
      <p>El mecánico registra la reparación. Recepción completa la cotización.</p>
    </>
  ),
  cliente: (
    <>
      <p className="recorrido-documento-rotulo">Correo de ejemplo</p>
      <strong>Tu Cronos está listo para retirar.</strong>
      <p>Podés ver la etapa y las fotos del trabajo en tu portal.</p>
      <span className="recorrido-sello">LISTO</span>
      <p className="recorrido-ficha-pie">
        Después del pago y la entrega, la reparación queda en el historial.
      </p>
    </>
  ),
}

// Las tres versiones de cada pieza están apiladas y sólo se ve la activa. Las demás
// esperan arriba ("antes") o abajo ("despues"): por eso el cambio sigue la dirección
// del scroll y se puede interrumpir a mitad de camino.
function PorEtapa({ activa, className = '', children }) {
  return ESCENAS.map((etapa, indice) => (
    <div
      key={etapa.id}
      className={`recorrido-pieza ${className}`}
      data-de={etapa.id}
      data-lugar={indice === activa ? 'activa' : indice < activa ? 'antes' : 'despues'}
      aria-hidden={indice !== activa}
    >
      {children(etapa)}
    </div>
  ))
}

// Caso ficticio coherente con la portada. Foto local de Gustavo Fring,
// Pexels 6870299: ilustra el trabajo, no es una foto de ese cliente.
export default function RecorridoInicio() {
  const [activa, setActiva] = useState(0)
  const botones = useRef({ ficha: [], escenas: [] })
  const escena = ESCENAS[activa]
  const { lista, irA } = useEtapaPorScroll(setActiva)

  function elegir(indice) {
    if (!irA(indice)) setActiva(indice)
  }

  function recorrerEtapas(evento, indice, grupo) {
    const destinos = { ArrowRight: indice + 1, ArrowDown: indice + 1, ArrowLeft: indice - 1, ArrowUp: indice - 1, Home: 0, End: ESCENAS.length - 1 }
    if (!(evento.key in destinos) || evento.ctrlKey || evento.metaKey || evento.altKey) return
    evento.preventDefault()
    const siguiente = (destinos[evento.key] + ESCENAS.length) % ESCENAS.length
    elegir(siguiente)
    botones.current[grupo][siguiente]?.focus({ preventScroll: true })
  }

  return (
    <section id="recorrido" aria-labelledby="recorrido-inicio-titulo" className="landing-seccion scroll-mt-20">
      <div className="landing-caja recorrido-inicio">
        <header className="recorrido-inicio-entrada">
          <h2 id="recorrido-inicio-titulo" className="landing-titulo">
            Un cambio de pastillas, una sola orden.
          </h2>
          <p className="recorrido-inicio-bajada">
            El Fiat Cronos llega con ruido al frenar. Una misma orden conecta lo que
            hace el taller con lo que ve su dueño.
          </p>
        </header>

        {/* En celular elige la etapa; con la ficha fija la reemplazan los títulos y el scroll. */}
        <div className="recorrido-selector" role="group" aria-label="Elegir la etapa de la ficha">
          {ESCENAS.map((paso, indice) => (
            <button
              key={paso.id}
              ref={(nodo) => { botones.current.ficha[indice] = nodo }}
              type="button"
              aria-pressed={activa === indice}
              aria-controls="recorrido-ficha"
              onClick={() => elegir(indice)}
              onKeyDown={(evento) => recorrerEtapas(evento, indice, 'ficha')}
            >
              {paso.rol}
            </button>
          ))}
        </div>

        <figure className="recorrido-ficha-figura" data-animar-en-vista>
          <div id="recorrido-ficha" className="recorrido-ficha" data-etapa={escena.id}>
            <div className="recorrido-ficha-cabecera">
              <div className="recorrido-pila recorrido-ficha-documento">
                <PorEtapa activa={activa}>{(etapa) => etapa.documento}</PorEtapa>
              </div>
              <div className="recorrido-pila recorrido-ficha-estado">
                <PorEtapa activa={activa}>{(etapa) => etapa.estado}</PorEtapa>
              </div>
            </div>
            <div className="recorrido-ficha-vehiculo">
              <div>
                <span>FIAT</span>
                <strong>Cronos</strong>
              </div>
              <span className="recorrido-patente">
                <span aria-hidden="true">ARGENTINA</span>
                <strong>AB 123 CD</strong>
              </span>
            </div>
            <FotoInspeccion activa={escena.id === 'mecanico'} />
            <div className="recorrido-pila recorrido-documentos">
              <PorEtapa activa={activa} className="recorrido-documento">
                {(etapa) => DOCUMENTOS[etapa.id]}
              </PorEtapa>
            </div>
          </div>
          <figcaption>Una reparación de ejemplo.</figcaption>
          <span className="sr-only" role="status" aria-live="polite" aria-atomic="true">
            {escena.documento}: {escena.estado}.
          </span>
        </figure>

        <ol ref={lista} className="recorrido-inicio-escenas" aria-label="Recorrido de la misma orden">
          {ESCENAS.map(({ id, titulo, texto }, indice) => (
            <li key={id} data-activa={activa === indice}>
              <h3>
                <button
                  ref={(nodo) => { botones.current.escenas[indice] = nodo }}
                  type="button"
                  aria-pressed={activa === indice}
                  aria-controls="recorrido-ficha"
                  onClick={() => elegir(indice)}
                  onKeyDown={(evento) => recorrerEtapas(evento, indice, 'escenas')}
                >
                  {titulo}
                </button>
              </h3>
              <p className="recorrido-inicio-texto">{texto}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
