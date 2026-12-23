import { useEffect, useLayoutEffect, useRef } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import FondoTaller from '@/components/landing/FondoTaller'
import Encabezado from '@/components/landing/Encabezado'
import Hero from '@/components/landing/Hero'
import RecorridoInicio from '@/components/landing/RecorridoInicio'
import TableroInicio from '@/components/landing/TableroInicio'
import Funciones from '@/components/landing/Funciones'
import ComoFunciona from '@/components/landing/ComoFunciona'
import Confianza from '@/components/landing/Confianza'
import Planes from '@/components/landing/Planes'
import Preguntas from '@/components/landing/Preguntas'
import CierreDemo from '@/components/landing/CierreDemo'
import Contacto from '@/components/landing/Contacto'
import Pie from '@/components/landing/Pie'
import useMetaPagina from '@/hooks/useMetaPagina'
import '@/styles/portada-taller.css'

const PAGINAS = {
  inicio: { titulo: 'Boxly · Gestión para talleres mecánicos', ruta: '/' },
  producto: { titulo: 'Producto · Boxly', ruta: '/boxly/producto' },
  planes: { titulo: 'Planes y precios · Boxly', ruta: '/boxly/planes' },
}

// Conserva los enlaces compartidos antes de separar la página de Producto.
const ANCLAS_PRODUCTO = new Set(['funciones', 'como-funciona', 'inspeccion-taller', 'producto', 'seguridad', 'preguntas'])

export default function Landing({ pagina = 'inicio' }) {
  const { hash, search } = useLocation()
  const ancla = hash.slice(1).split('?')[0]
  if (pagina === 'inicio' && ANCLAS_PRODUCTO.has(ancla)) {
    return <Navigate replace to={{ pathname: PAGINAS.producto.ruta, search, hash }} />
  }
  return <PaginaPublica pagina={pagina} ancla={ancla} />
}

function PaginaPublica({ pagina, ancla }) {
  const contenido = useRef(null)
  const anterior = useRef(pagina)
  const { titulo, ruta } = PAGINAS[pagina]
  useMetaPagina(titulo, { ruta })

  useLayoutEffect(() => {
    if (anterior.current !== pagina) {
      contenido.current.focus({ preventScroll: true })
      anterior.current = pagina
    }
    if (ancla) {
      // También cubre los enlaces #contacto?plan=… que precargan el formulario.
      document.getElementById(ancla)?.scrollIntoView?.({ block: 'start' })
    } else if (window.scrollY > 0) {
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
  }, [pagina, ancla])

  useEffect(() => {
    if (!window.IntersectionObserver) return

    // El encabezado sticky ocupa los primeros 64 px de la pantalla.
    const observador = new IntersectionObserver((entradas) => {
      for (const entrada of entradas) {
        entrada.target.dataset.enVista = String(entrada.isIntersecting && entrada.intersectionRatio > 0)
      }
    }, { rootMargin: '-64px 0px 0px', threshold: [0, 0.001] })

    const piezas = contenido.current.querySelectorAll('[data-animar-en-vista]')
    piezas.forEach((pieza) => observador.observe(pieza))
    return () => observador.disconnect()
  }, [pagina])

  return (
    <div className="landing min-h-screen bg-g900 text-ink">
      <FondoTaller />
      <Encabezado pagina={pagina} />
      <main id="contenido" ref={contenido} tabIndex={-1}>
        {pagina === 'inicio' && (
          <>
            <Hero />
            <RecorridoInicio />
            <TableroInicio />
            <Planes resumen />
            <Contacto />
          </>
        )}
        {pagina === 'producto' && (
          <>
            <Funciones />
            <ComoFunciona />
            <Confianza />
            <Preguntas />
            <CierreDemo otra={{ ruta: '/boxly/planes', texto: 'Ver los planes' }} />
          </>
        )}
        {pagina === 'planes' && (
          <>
            <Planes />
            <CierreDemo otra={{ ruta: '/boxly/producto', texto: 'Ver cómo funciona' }} />
          </>
        )}
      </main>
      <Pie />
    </div>
  )
}
