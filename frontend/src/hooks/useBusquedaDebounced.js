import { useEffect, useState } from 'react'

export const ESPERA_BUSQUEDA_MS = 300

/* Término de búsqueda "asentado": el texto sin espacios de los bordes, recién
   cuando se deja de tipear `espera` ms. `alCambiar` (p. ej. volver a la
   primera página) corre solo cuando el término cambia de verdad: al montar
   no se dispara, así un "siguiente" tocado enseguida no se pierde. */
export default function useBusquedaDebounced(texto, { espera = ESPERA_BUSQUEDA_MS, alCambiar } = {}) {
  const [termino, setTermino] = useState(() => String(texto ?? '').trim())

  useEffect(() => {
    const nuevo = String(texto ?? '').trim()
    if (nuevo === termino) return
    const temporizador = setTimeout(() => {
      setTermino(nuevo)
      alCambiar?.()
    }, espera)
    return () => clearTimeout(temporizador)
  }, [texto, termino, espera, alCambiar])

  return termino
}
