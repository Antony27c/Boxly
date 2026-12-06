import { useState } from 'react'
import Modal from '@/components/ui/Modal'
import Icono from '@/components/ui/Icono'
import '@/styles/vista-previa.css'
import MaquetaHoy from '@/components/landing/maquetas/MaquetaHoy'
import MaquetaOrden from '@/components/landing/maquetas/MaquetaOrden'
import MaquetaPortal from '@/components/landing/maquetas/MaquetaPortal'

// Vista previa del producto: maquetas en HTML/CSS de pantallas reales (no
// capturas). Las miniaturas son decorativas y su descripción va en el
// figcaption; la ampliación permite leerlas con datos de ejemplo.
const PANTALLAS = [
  {
    id: 'orden',
    titulo: 'La orden',
    texto: 'Una orden en diagnóstico con sus líneas: trabajos, repuestos y lo que falta cotizar.',
    Maqueta: MaquetaOrden,
  },
  {
    id: 'portal',
    titulo: 'El seguimiento del cliente',
    texto: 'Lo que ve tu cliente en el celular: la etapa, la entrega estimada y las novedades con fotos.',
    Maqueta: MaquetaPortal,
  },
  {
    id: 'hoy',
    titulo: 'El tablero de hoy',
    texto: 'Turnos del día, autos listos para entregar, cobros por aprobar y repuestos con stock bajo.',
    Maqueta: MaquetaHoy,
  },
]

const ZOOM_MINIMO = 75
const ZOOM_MAXIMO = 200

function PantallaAmpliada({ pantalla, onCerrar }) {
  const [zoom, setZoom] = useState(100)
  const { id, titulo, texto, Maqueta } = pantalla

  function cambiarZoom(valor) {
    setZoom((actual) => Math.min(ZOOM_MAXIMO, Math.max(ZOOM_MINIMO, actual + valor)))
  }

  function teclado(evento) {
    if (evento.ctrlKey || evento.metaKey || evento.altKey) return
    if (evento.key === '+' || evento.key === '=') {
      evento.preventDefault()
      cambiarZoom(25)
    } else if (evento.key === '-') {
      evento.preventDefault()
      cambiarZoom(-25)
    } else if (evento.key === '0') {
      evento.preventDefault()
      setZoom(100)
    }
  }

  return (
    <Modal abierto titulo={titulo} descripcion={texto} onCerrar={onCerrar} ancho="max-w-5xl">
      <div className="vista-previa-ampliada">
        <div className="vista-previa-herramientas">
          <span className="vista-previa-ejemplo">Pantalla de ejemplo</span>
          <div className="vista-previa-zoom" role="group" aria-label="Tamaño de la vista previa">
            <button type="button" aria-label="Reducir zoom" disabled={zoom === ZOOM_MINIMO} onClick={() => cambiarZoom(-25)}>−</button>
            <button type="button" aria-label="Restablecer zoom al 100%" onClick={() => setZoom(100)}><span aria-live="polite" aria-atomic="true">{zoom}%</span></button>
            <button type="button" aria-label="Aumentar zoom" disabled={zoom === ZOOM_MAXIMO} onClick={() => cambiarZoom(25)}>+</button>
          </div>
        </div>
        <p id={`vista-previa-ayuda-${id}`} className="vista-previa-ayuda">Deslizá para recorrer la pantalla. Con teclado: flechas para desplazarte; +, − y 0 para el zoom.</p>
        <div
          className="vista-previa-visor"
          role="region"
          aria-label={`Vista ampliada: ${titulo}`}
          aria-describedby={`vista-previa-ayuda-${id}`}
          tabIndex={0}
          onKeyDown={teclado}
        >
          <div className="vista-previa-lienzo" data-pantalla={id} style={{ zoom: zoom / 100 }}>
            <Maqueta />
          </div>
        </div>
        <p className="vista-previa-nota">Los nombres, vehículos y montos son ficticios. Esta vista es ilustrativa.</p>
      </div>
    </Modal>
  )
}

export default function VistaPrevia() {
  const [pantalla, setPantalla] = useState(null)

  return (
    <section id="producto" aria-labelledby="producto-titulo" className="landing-seccion scroll-mt-20 overflow-hidden">
      <div className="landing-caja">
        <p className="landing-chip">El producto</p>
        <h2 id="producto-titulo" className="landing-titulo mt-3">
          Así se ve Boxly
        </h2>
        <p className="landing-bajada">
          Pantallas del sistema, en la compu y en el celular. Los nombres, autos y montos son de ejemplo.
        </p>

        <div className="mt-10 grid items-start gap-10 md:grid-cols-2 lg:grid-cols-3 lg:gap-8">
          {PANTALLAS.map(({ id, titulo, texto, Maqueta }) => (
            <figure key={id} data-maqueta={id} className="min-w-0">
              <div className="vista-previa-miniatura">
                <div aria-hidden="true">
                  <span className="absolute -top-3 right-3 z-10 rounded-full border border-graphite-600 bg-graphite-800 px-2 py-0.5 text-[0.65rem] font-semibold uppercase tracking-wider text-muted">
                    Ejemplo
                  </span>
                  <Maqueta />
                </div>
                <button
                  type="button"
                  className="vista-previa-abrir"
                  aria-label={`Ampliar: ${titulo}`}
                  aria-haspopup="dialog"
                  onClick={() => setPantalla(PANTALLAS.find((item) => item.id === id))}
                >
                  <span><Icono nombre="buscar" className="h-4 w-4" /> Ampliar</span>
                </button>
              </div>
              <figcaption className="mt-4">
                <span className="block font-bold">{titulo}</span>
                <span className="mt-1 block text-sm text-muted">{texto}</span>
              </figcaption>
            </figure>
          ))}
        </div>
      </div>
      {pantalla && <PantallaAmpliada key={pantalla.id} pantalla={pantalla} onCerrar={() => setPantalla(null)} />}
    </section>
  )
}
