import { useState } from 'react'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import CampoClave from '@/components/ui/CampoClave'
import Field from '@/components/ui/Field'
import { useAuth } from '@/context/AuthContext'
import { authService } from '@/services/auth'

const VACIO = { email: '', password: '' }
const FORMATO_EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/* Cambio de correo en dos pasos: acá se pide (con la contraseña actual) y el
   servidor manda un enlace al correo NUEVO. Hasta que se confirme desde ahí, el
   correo de siempre sigue siendo el válido. */
export default function FormCambioEmail({ onListo, onCancelar }) {
  const { token, usuario } = useAuth()
  const [datos, setDatos] = useState(VACIO)
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [aviso, setAviso] = useState('')

  function cambiar(campo, valor) {
    setDatos((previo) => ({ ...previo, [campo]: valor }))
    if (errores[campo]) setErrores((previo) => ({ ...previo, [campo]: undefined }))
    if (errorApi) setErrorApi('')
    if (aviso) setAviso('')
  }

  async function enviar(evento) {
    evento.preventDefault()
    const email = datos.email.trim()
    const encontrados = {}
    if (!FORMATO_EMAIL.test(email) || email.length > 120) encontrados.email = 'Ingresá un correo válido.'
    else if (email.toLowerCase() === usuario?.email?.toLowerCase())
      encontrados.email = 'Ese ya es el correo de tu cuenta.'
    if (!datos.password) encontrados.password = 'Ingresá tu contraseña actual.'
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    setEnviando(true)
    setErrorApi('')
    try {
      const respuesta = await authService.solicitarCambioEmail(
        { email_nuevo: email, password_actual: datos.password },
        token,
      )
      setDatos(VACIO)
      setAviso(respuesta.detail)
      onListo?.(respuesta)
    } catch (error) {
      setErrorApi(error.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={enviar} noValidate className="space-y-4" data-lectura>
      {errorApi && <Alert>{errorApi}</Alert>}
      {aviso && <Alert tipo="success">{aviso}</Alert>}
      <Field
        label="Correo nuevo"
        type="email"
        autoComplete="off"
        icono="correo"
        value={datos.email}
        onChange={(e) => cambiar('email', e.target.value)}
        error={errores.email}
        disabled={enviando}
        ayuda="Te mandamos un enlace para confirmarlo. Hasta entonces seguís entrando con el correo actual."
      />
      <CampoClave
        label="Contraseña actual"
        autoComplete="current-password"
        icono="llave"
        value={datos.password}
        onChange={(e) => cambiar('password', e.target.value)}
        error={errores.password}
        disabled={enviando}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" cargando={enviando}>
          {enviando ? 'Enviando…' : 'Enviar enlace de confirmación'}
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
