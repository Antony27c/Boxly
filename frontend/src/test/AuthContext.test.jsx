import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { haySesionVencida, olvidarSesionVencida } from '@/lib/sesion'
import { authService } from '@/services/auth'

vi.mock('@/services/auth', () => ({
  authService: {
    login: vi.fn(),
    perfil: vi.fn().mockResolvedValue({ id: 1, rol: 'admin' }),
    logout: vi.fn(),
  },
}))

function Sonda() {
  const { usuario, autenticado, logout } = useAuth()
  return (
    <>
      <div data-testid="estado">
        {autenticado ? 'auth' : 'no-auth'}:{usuario ? 'user' : 'sin-user'}
      </div>
      <button onClick={logout}>Salir</button>
    </>
  )
}

function jwtQueVence(segundos) {
  const cuerpo = btoa(JSON.stringify({ sub: '1', exp: Math.floor(Date.now() / 1000) + segundos }))
  return `cabecera.${cuerpo}.firma`
}

describe('AuthProvider', () => {
  beforeEach(() => {
    localStorage.clear()
    olvidarSesionVencida()
    authService.logout.mockReset()
  })

  it('un JSON corrupto en el storage no rompe y limpia la clave', () => {
    localStorage.setItem('boxly_usuario', '{json roto')
    expect(() => render(<AuthProvider><Sonda /></AuthProvider>)).not.toThrow()
    expect(localStorage.getItem('boxly_usuario')).toBeNull()
    expect(screen.getByTestId('estado')).toHaveTextContent('no-auth:sin-user')
  })

  it('un usuario válido guardado se restaura', () => {
    localStorage.setItem('boxly_usuario', JSON.stringify({ id: 7, nombre: 'Ana', rol: 'admin' }))
    render(<AuthProvider><Sonda /></AuthProvider>)
    expect(screen.getByTestId('estado')).toHaveTextContent('no-auth:user')
  })

  it('salir avisa al servidor con el token y cierra igual si la red falla', async () => {
    const token = jwtQueVence(3600)
    localStorage.setItem('boxly_token', token)
    authService.logout.mockRejectedValue(new Error('sin red'))
    render(<AuthProvider><Sonda /></AuthProvider>)
    expect(screen.getByTestId('estado')).toHaveTextContent('auth:')

    fireEvent.click(screen.getByRole('button', { name: 'Salir' }))

    expect(authService.logout).toHaveBeenCalledWith(token)
    expect(screen.getByTestId('estado')).toHaveTextContent('no-auth:sin-user')
    expect(localStorage.getItem('boxly_token')).toBeNull()
    expect(haySesionVencida()).toBe(false)
  })

  it('cuando vence el token cierra la sesión y deja el aviso para el login', async () => {
    localStorage.setItem('boxly_token', jwtQueVence(-10))
    render(<AuthProvider><Sonda /></AuthProvider>)

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('no-auth'))
    expect(haySesionVencida()).toBe(true)
    expect(authService.logout).not.toHaveBeenCalled()
  })
})
