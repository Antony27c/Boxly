import { useEffect, useState } from 'react'
import { useAuth } from '@/context/AuthContext'
import { useTema } from '@/context/TemaContext'
import { urlArchivo } from '@/lib/api'
import { VARIABLES, esColor, paleta } from '@/lib/marca'
import { tallerService } from '@/services/taller'

/**
 * Marca propia del taller en el portal de sus clientes. Pone el color en las
 * variables del tema y devuelve { nombre, logo }, o null si no hay marca.
 */
export default function useMarcaCliente(activa) {
  const { token } = useAuth()
  const { oscuro } = useTema()
  const [taller, setTaller] = useState(null)

  useEffect(() => {
    if (!activa || !token) return undefined
    let vigente = true
    tallerService
      .obtener(token)
      .then((datos) => vigente && setTaller(datos))
      .catch(() => {}) // Sin esos datos el portal queda con la imagen de Boxly.
    return () => {
      vigente = false
      setTaller(null)
    }
  }, [activa, token])

  const color = taller?.marca_color
  useEffect(() => {
    if (!esColor(color)) return undefined
    const { style } = document.documentElement
    for (const [variable, valor] of Object.entries(paleta(color, oscuro))) style.setProperty(variable, valor)
    return () => VARIABLES.forEach((variable) => style.removeProperty(variable))
  }, [color, oscuro])

  if (!color && !taller?.marca_logo_url) return null
  return { nombre: taller.nombre, logo: taller.marca_logo_url ? urlArchivo(taller.marca_logo_url) : null }
}
