import { useState } from 'react'
import Modal from '@/components/ui/Modal'
import Icono from '@/components/ui/Icono'
import MaquetaHoy from '@/components/landing/maquetas/MaquetaHoy'
import MaquetaMetricas from '@/components/landing/maquetas/MaquetaMetricas'
import MaquetaMiTrabajo from '@/components/landing/maquetas/MaquetaMiTrabajo'
import MaquetaOrden from '@/components/landing/maquetas/MaquetaOrden'
import MaquetaPortal from '@/components/landing/maquetas/MaquetaPortal'
import '@/styles/vista-previa.css'

// Maquetas en HTML/CSS de pantallas reales (no capturas). La miniatura es decorativa y
// su descripción va en el figcaption; la ampliación permite leerla con datos de ejemplo.
const PANTALLAS = {
  hoy: {
    titulo: 'El tablero de hoy',
    texto: 'Turnos del día, autos listos para entregar, cobros por aprobar y repuestos con stock bajo.',
    Maqueta: MaquetaHoy,
  },
  mecanico: {
    titulo: 'Mi trabajo',
    texto: 'Las órdenes abiertas del mecánico en el celular, con el paso que le toca en cada una.',
    Maqueta: MaquetaMiTrabajo,
    celular: true,
  },
  metricas: {
    titulo: 'Las métricas del taller',
    texto: 'Órdenes cerradas, facturado y tiempo promedio del período, comparados con el anterior.',
    Maqueta: MaquetaMetricas,
  },
  portal: {
    titulo: 'El seguimiento del cliente',
    texto: 'Lo que ve tu cliente en el celular: la etapa, la entrega estimada y las novedades con fotos.',
    Maqueta: MaquetaPortal,
    celular: true,
  },
  orden: {
    titulo: 'La orden',
    texto: 'Una orden en diagnóstico con sus líneas: trabajos, repuestos y lo que falta cotizar.',
    Maqueta: MaquetaOrden,
  },
}

const ZOOM_MINIMO = 75
const ZOOM_MAXIMO = 200

function PantallaAmpliada({ pantalla, onCerrar }) {
  const [zoom, setZoom] = useState(100)
  const { id, titulo, texto, Maqueta, celular } = pantalla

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
          <div className="vista-previa-lienzo" data-celular={celular} style={{ zoom: zoom / 100 }}>
            <Maqueta />
          </div>
        </div>
        <p className="vista-previa-nota">Los nombres, vehículos y montos son ficticios. Esta vista es ilustrativa.</p>
      </div>
    </Modal>
  )
}

export default function PantallaEjemplo({ id, className = '' }) {
  const [ampliada, setAmpliada] = useState(false)
  const pantalla = { id, ...PANTALLAS[id] }
  const { titulo, texto, Maqueta } = pantalla

  return (
    <figure data-maqueta={id} className={`min-w-0 ${className}`}>
      <div className="vista-previa-miniatura">
        <div aria-hidden="true">
          <Maqueta />
        </div>
        <button
          type="button"
          className="vista-previa-abrir"
          aria-label={`Ampliar: ${titulo}`}
          aria-haspopup="dialog"
          onClick={() => setAmpliada(true)}
        />
      </div>
      <figcaption className="vista-previa-pie">
        <span className="sr-only">{titulo}. {texto} </span>
        <Icono nombre="buscar" className="h-3.5 w-3.5" />
        <span>Datos de ejemplo. Tocá la pantalla para ampliarla.</span>
      </figcaption>
      {ampliada && <PantallaAmpliada pantalla={pantalla} onCerrar={() => setAmpliada(false)} />}
    </figure>
  )
}
