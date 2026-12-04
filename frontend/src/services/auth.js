import { api, authApi } from '@/lib/api'

export const authService = {
  login: authApi.login,
  perfil: authApi.perfil,
  // Invalida en el servidor los tokens del usuario (sube token_version).
  logout: (token) => api.post('/api/v1/auth/logout', {}, token),
  // El token de la invitación va en el cuerpo: en la URL quedaba en los logs del proxy.
  activacionInfo: (token) => api.post('/api/v1/auth/activacion/info', { token }),
  activar: authApi.activar,
  // Cambio de la clave propia: devuelve { access_token, usuario } (las otras sesiones se cierran).
  cambiarPassword: (datos, token) => api.post('/api/v1/auth/cambiar-password', datos, token),
  // Nombre y apellido propios: devuelve el usuario actualizado.
  actualizarPerfil: (datos, token) => api.patch('/api/v1/auth/me', datos, token),
  // Cambio de correo en dos pasos: el enlace llega al correo nuevo y el token va en el cuerpo.
  solicitarCambioEmail: (datos, token) => api.post('/api/v1/auth/cambiar-email/solicitar', datos, token),
  confirmarCambioEmail: (token) => api.post('/api/v1/auth/cambiar-email/confirmar', { token }),
}
