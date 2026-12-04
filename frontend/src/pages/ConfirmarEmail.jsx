import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import Alert from '@/components/ui/Alert'
import { clasesBoton } from '@/components/ui/ButtonClases'
import Loader from '@/components/ui/Loader'
import Logo from '@/components/ui/Logo'
import { useAuth } from '@/context/AuthContext'
import { authService } from '@/services/auth'

/* El token viaja en el fragmento (#token=…): el navegador no lo manda al servidor
   y no queda en los logs del proxy. */
function tokenDelEnlace({ hash }) {
  return new URLSearchParams(hash.replace(/^#/, '')).get('token') ?? ''
}

/* Destino del enlace que llega al correo NUEVO: confirma el cambio de correo. Se abre
   con o sin sesión. Al confirmar, el servidor cierra todas las sesiones, así que si
   había una abierta en este navegador se cierra también acá. */
export default function ConfirmarEmail() {
  const location = useLocation()
  const navigate = useNavigate()
  const { autenticado, logout } = useAuth()
  const [token] = useState(() => tokenDelEnlace(location))
  const [estado, setEstado] = useState(() => (token ? 'confirmando' : 'sinEnlace'))
  const [mensaje, setMensaje] = useState('')
  // El enlace se usa una sola vez: en desarrollo React monta los efectos dos veces.
  const enviado = useRef(false)

  // El token sale de la barra de direcciones (y del historial) apenas se lee.
  useEffect(() => {
    if (location.hash || location.search) navigate(location.pathname, { replace: true })
  }, [location, navigate])

  useEffect(() => {
    if (!token || enviado.current) return
    enviado.current = true
    authService
      .confirmarCambioEmail(token)
      .then((respuesta) => {
        setMensaje(respuesta.detail)
        setEstado('listo')
        if (autenticado) logout()
      })
      .catch((error) => {
        setMensaje(error.message)
        setEstado('error')
      })
  }, [token, autenticado, logout])

  return (
    <div className="flex min-h-screen items-center justify-center bg-graphite-900 px-5 py-12">
      <div className="w-full max-w-md animate-bay-in">
        <Logo tamano="md" />
        <h1 className="mt-8 text-2xl font-semibold tracking-tight">Confirmar tu correo</h1>

        {estado === 'confirmando' && (
          <div className="mt-6">
            <Loader texto="Confirmando tu correo…" />
          </div>
        )}

        {estado === 'sinEnlace' && (
          <div className="mt-6 space-y-5">
            <Alert>Falta el enlace de confirmación. Abrilo desde el correo que te mandamos.</Alert>
            <Link to="/login" className={clasesBoton('secundario')}>
              Ir a iniciar sesión
            </Link>
          </div>
        )}

        {estado === 'error' && (
          <div className="mt-6 space-y-5">
            <Alert>{mensaje}</Alert>
            <Link to="/login" className={clasesBoton('secundario')}>
              Ir a iniciar sesión
            </Link>
          </div>
        )}

        {estado === 'listo' && (
          <div className="mt-6 space-y-5">
            <Alert tipo="success">{mensaje}</Alert>
            <p className="text-sm text-muted">
              Por seguridad cerramos tus sesiones abiertas: entrá de nuevo con tu correo nuevo.
            </p>
            <Link to="/login" className={clasesBoton('primario')}>
              Iniciar sesión
            </Link>
          </div>
        )}
      </div>
    </div>
  )
}
