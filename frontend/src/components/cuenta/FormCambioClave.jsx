import { useState } from 'react'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import CampoClave from '@/components/ui/CampoClave'
import { useAuth } from '@/context/AuthContext'
import { authService } from '@/services/auth'

const VACIO = { actual: '', nueva: '', repetida: '' }

// Misma política que el backend (CambioPasswordRequest): 8 a 72, letras y números.
function validarCambioClave({ actual, nueva, repetida }) {
  const errores = {}
  if (!actual) errores.actual = 'Ingresá tu contraseña actual.'
  if (!nueva) errores.nueva = 'Elegí una contraseña nueva.'
  else if (nueva.length < 8 || nueva.length > 72)
    errores.nueva = 'La contraseña debe tener entre 8 y 72 caracteres.'
  else if (/^\d+$/.test(nueva) || /^\p{L}+$/u.test(nueva))
    errores.nueva = 'La contraseña debe combinar letras y números.'
  else if (nueva === actual) errores.nueva = 'Tiene que ser distinta de la actual.'
  if (repetida !== nueva) errores.repetida = 'Las contraseñas no coinciden.'
  return errores
}

/* Cambio de la clave propia (personal y clientes). Al terminar, el servidor
   cierra las otras sesiones y devuelve un token nuevo, que queda guardado. */
export default function FormCambioClave({ onListo, onCancelar, textoBoton = 'Cambiar contraseña' }) {
  const { token, actualizarSesion } = useAuth()
  const [datos, setDatos] = useState(VACIO)
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [enviando, setEnviando] = useState(false)

  function cambiar(campo, valor) {
    setDatos((previo) => ({ ...previo, [campo]: valor }))
    if (errores[campo]) setErrores((previo) => ({ ...previo, [campo]: undefined }))
    if (errorApi) setErrorApi('')
  }

  async function enviar(evento) {
    evento.preventDefault()
    const encontrados = validarCambioClave(datos)
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    setEnviando(true)
    setErrorApi('')
    try {
      const sesion = await authService.cambiarPassword(
        { password_actual: datos.actual, password_nueva: datos.nueva },
        token,
      )
      const usuario = actualizarSesion(sesion)
      setDatos(VACIO)
      onListo?.(usuario)
    } catch (error) {
      setErrorApi(error.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    // data-lectura: cambiar la clave propia sigue andando con el taller en solo lectura.
    <form onSubmit={enviar} noValidate className="space-y-4" data-lectura>
      {errorApi && <Alert>{errorApi}</Alert>}
      <CampoClave
        label="Contraseña actual"
        autoComplete="current-password"
        icono="llave"
        value={datos.actual}
        onChange={(e) => cambiar('actual', e.target.value)}
        error={errores.actual}
        disabled={enviando}
      />
      <CampoClave
        label="Contraseña nueva"
        autoComplete="new-password"
        icono="llave"
        value={datos.nueva}
        onChange={(e) => cambiar('nueva', e.target.value)}
        error={errores.nueva}
        disabled={enviando}
        ayuda="Mínimo 8 caracteres, combinando letras y números."
      />
      <CampoClave
        label="Repetí la contraseña nueva"
        autoComplete="new-password"
        icono="llave"
        value={datos.repetida}
        onChange={(e) => cambiar('repetida', e.target.value)}
        error={errores.repetida}
        disabled={enviando}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" cargando={enviando}>
          {enviando ? 'Guardando…' : textoBoton}
        </Button>
        {onCancelar && (
          <Button variante="fantasma" onClick={onCancelar} disabled={enviando} data-lectura>
            Cancelar
          </Button>
        )}
      </div>
    </form>
  )
}
