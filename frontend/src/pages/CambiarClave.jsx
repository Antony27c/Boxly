import { useNavigate } from 'react-router-dom'
import FormCambioClave from '@/components/cuenta/FormCambioClave'
import Logo from '@/components/ui/Logo'
import { useAuth } from '@/context/AuthContext'
import { inicioSegunRol } from '@/routes/navegacion'

/* Pantalla de cambio obligatorio: quien entró con una contraseña temporal
   (alta de taller o restablecimiento) la ve antes que cualquier otra. */
export default function CambiarClave() {
  const { usuario, logout } = useAuth()
  const navigate = useNavigate()
  const obligatorio = Boolean(usuario?.debe_cambiar_password)

  return (
    <div className="flex min-h-screen items-center justify-center bg-graphite-900 px-5 py-12">
      <div className="w-full max-w-md animate-bay-in">
        <Logo tamano="md" />
        <h1 className="mt-8 text-2xl font-semibold tracking-tight">Elegí tu contraseña</h1>
        <p className="mt-2 text-sm text-muted">
          {obligatorio
            ? 'Entraste con una contraseña temporal. Para seguir, elegí una propia: la temporal deja de servir.'
            : 'Cambiá tu contraseña. Las otras sesiones abiertas se van a cerrar.'}
        </p>
        <div className="mt-6">
          <FormCambioClave
            textoBoton="Guardar y seguir"
            onListo={(actualizado) => navigate(inicioSegunRol(actualizado?.rol), { replace: true })}
          />
        </div>
        <button type="button" onClick={logout} className="mt-6 text-sm text-muted hover:underline">
          Salir
        </button>
      </div>
    </div>
  )
}
