import { Navigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'
import Loader from '@/components/ui/Loader'
import { inicioSegunRol } from '@/routes/navegacion'
import Landing from '@/pages/Landing'

// Ruta "/": sin sesión muestra la landing; con sesión manda a cada usuario a su inicio.
export default function Raiz() {
  const { autenticado, usuario, cargandoSesion } = useAuth()
  const [parametros] = useSearchParams()

  if (cargandoSesion) return <Loader texto="Verificando sesión…" />
  if (!autenticado || !usuario?.rol) return <Landing />

  // Vuelta de Mercado Pago después de autorizar el débito automático.
  if (parametros.has('preapproval_id')) return <Navigate to="/suscripcion" replace />

  return <Navigate to={inicioSegunRol(usuario.rol)} replace />
}
