import { useCallback, useEffect, useRef, useState } from 'react'
import { useAuth } from '@/context/AuthContext'

/* Carga un recurso con `cargador(token)` y lo vuelve a pedir cuando cambia el
   cargador. Con `clave` (p. ej. el id de la ruta), los datos de otra clave no
   se muestran: al pasar de la orden 1 a la 2 se ve "cargando" y no la orden 1
   con la URL de la 2. Sin clave se conservan mientras recarga (listas que
   cambian de filtro o de página no parpadean). */
export default function useRecurso(cargador, { clave } = {}) {
  const { token } = useAuth()
  const [estado, setEstado] = useState({ clave, datos: null })
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const peticion = useRef(0)

  const recargar = useCallback(async () => {
    peticion.current += 1
    const actual = peticion.current
    setCargando(true)
    setError('')
    try {
      const resultado = await cargador(token)
      // Si arrancó otra carga más nueva, esta respuesta ya quedó vieja: no pisa los datos.
      if (peticion.current === actual) setEstado({ clave, datos: resultado })
    } catch (problema) {
      if (peticion.current === actual) {
        setEstado((previo) => (previo.clave === clave ? previo : { clave, datos: null }))
        setError(problema.message)
      }
    } finally {
      if (peticion.current === actual) setCargando(false)
    }
  }, [cargador, token, clave])

  useEffect(() => {
    // Se difiere un tick para no marcar el estado de carga de forma síncrona en el efecto.
    const temporizador = setTimeout(recargar, 0)
    return () => clearTimeout(temporizador)
  }, [recargar])

  const vigente = estado.clave === clave
  return {
    datos: vigente ? estado.datos : null,
    cargando: cargando || !vigente,
    error: vigente ? error : '',
    recargar,
  }
}
