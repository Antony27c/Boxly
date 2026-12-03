import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'

/* Con una contraseña temporal (debe_cambiar_password) no se entra a ninguna
   pantalla privada hasta cambiarla: la API igual responde 403 a todo lo demás. */
export default function GuardiaClave() {
  const { usuario } = useAuth()
  if (usuario?.debe_cambiar_password) return <Navigate to="/cambiar-clave" replace />
  return <Outlet />
}
