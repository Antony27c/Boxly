import { useRef, useState } from 'react'
import Button from '@/components/ui/Button'
import { useAuth } from '@/context/AuthContext'
import { useToast } from '@/context/ToastContext'
import { ordenesService } from '@/services/ordenes'
import { TAMANO_MAXIMO, TIPOS_IMAGEN } from './ImagenesOrden'

/* Sacar o elegir una foto del trabajo: el cliente la ve en el presupuesto. */
export default function FotoLinea({ orden, linea, onSubida }) {
  const { token } = useAuth()
  const { avisar } = useToast()
  const entrada = useRef(null)
  const [subiendo, setSubiendo] = useState(false)

  async function subir(evento) {
    const archivo = evento.target.files?.[0]
    evento.target.value = ''
    if (!archivo) return
    if (!TIPOS_IMAGEN.split(',').includes(archivo.type)) return avisar('Ese archivo no es una imagen.', { tipo: 'error' })
    if (archivo.size > TAMANO_MAXIMO) return avisar('La foto pesa más de 5 MB.', { tipo: 'error' })
    setSubiendo(true)
    try {
      await ordenesService.subirImagen(orden.id, archivo, orden.estado, token, linea.id)
      avisar(`Foto agregada a "${linea.descripcion}".`)
      onSubida?.()
    } catch (problema) {
      avisar(problema.message, { tipo: 'error' })
    } finally {
      setSubiendo(false)
    }
  }

  return (
    <>
      <input ref={entrada} type="file" accept={TIPOS_IMAGEN} className="hidden" onChange={subir} />
      <Button
        variante="fantasma"
        cargando={subiendo}
        aria-label={`Agregar una foto de ${linea.descripcion}`}
        onClick={() => entrada.current?.click()}
      >
        Foto
      </Button>
    </>
  )
}
