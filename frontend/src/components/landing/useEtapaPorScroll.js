import { useCallback, useEffect, useRef } from 'react'
import { prefiereMenosMovimiento } from '@/lib/movimiento'

// Mismas condiciones que dejan fija la ficha en styles/recorrido-inicio.css. En
// pantallas angostas o bajas la ficha no queda fija: ahí la etapa se elige tocando.
const FICHA_FIJA = '(min-width: 768px) and (min-height: 660px)'
// Una etapa se activa cuando su texto cruza el 65% del alto de la pantalla.
const LINEA_DE_LECTURA = '-65% 0px -35% 0px'

/**
 * Avanza la etapa activa mientras se baja por la lista.
 * Devuelve la ref de la lista y `irA(indice)`, que lleva el scroll a esa etapa y
 * responde false cuando la ficha no está fija (ahí quien llama cambia la etapa).
 */
export default function useEtapaPorScroll(alCambiar) {
  const lista = useRef(null)

  useEffect(() => {
    if (!window.IntersectionObserver || !window.matchMedia) return undefined
    const consulta = window.matchMedia(FICHA_FIJA)
    const etapas = [...lista.current.children]
    const observador = new IntersectionObserver((entradas) => {
      if (!consulta.matches) return
      for (const entrada of entradas) {
        if (entrada.isIntersecting) alCambiar(etapas.indexOf(entrada.target))
      }
    }, { rootMargin: LINEA_DE_LECTURA })
    etapas.forEach((etapa) => observador.observe(etapa))
    return () => observador.disconnect()
  }, [alCambiar])

  const irA = useCallback((indice) => {
    if (!window.IntersectionObserver || !window.matchMedia?.(FICHA_FIJA).matches) return false
    lista.current.children[indice].scrollIntoView({
      block: 'center',
      behavior: prefiereMenosMovimiento() ? 'instant' : 'smooth',
    })
    return true
  }, [])

  return { lista, irA }
}
