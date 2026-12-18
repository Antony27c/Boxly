import { useAutoAnimate } from '@formkit/auto-animate/react'
import { useEffect } from 'react'
import { prefiereMenosMovimiento } from '@/lib/movimiento'

// Curva ease-out marcada: arranca rápido y frena suave, así la respuesta se ve inmediata.
const OPCIONES = { duration: 220, easing: 'cubic-bezier(0.23, 1, 0.32, 1)' }

/**
 * Anima los hijos directos de una lista cuando entran, salen o cambian de lugar.
 *   const lista = useAnimarLista()
 *   <ul ref={lista}>{items.map(...)}</ul>
 *
 * Se apaga con "Reducir movimiento" de Boxly o del sistema, también si se cambia
 * con la página abierta. La librería no anima nada donde no hay ResizeObserver (jsdom).
 */
export default function useAnimarLista() {
  const [ref, habilitar] = useAutoAnimate(OPCIONES)

  useEffect(() => {
    const actualizar = () => habilitar(!prefiereMenosMovimiento())
    actualizar()

    const observador = new MutationObserver(actualizar)
    observador.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
    const consulta = typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-reduced-motion: reduce)') : null
    consulta?.addEventListener?.('change', actualizar)

    return () => {
      observador.disconnect()
      consulta?.removeEventListener?.('change', actualizar)
    }
  }, [habilitar])

  return ref
}
