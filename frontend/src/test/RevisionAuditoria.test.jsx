import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import LineaDeTiempo from '@/components/ordenes/LineaDeTiempo'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { api } from '@/lib/api'

vi.mock('@/services/auth', () => ({
  authService: {
    login: vi.fn(),
    perfil: vi.fn().mockResolvedValue({ id: 1, rol: 'admin' }),
    logout: vi.fn(),
  },
}))

function Sonda() {
  const { usuario } = useAuth()
  return <div data-testid="clave">{usuario?.debe_cambiar_password ? 'cambiar' : 'ok'}</div>
}

function responder403(codigo) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'No', codigo }), {
        status: 403,
        headers: { 'Content-Type': 'application/json' },
      }),
    ),
  )
}

describe('revisión después de la auditoría', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    localStorage.clear()
  })

  it('un 403 cambio_password_obligatorio marca al usuario para cambiar la clave', async () => {
    localStorage.setItem('boxly_usuario', JSON.stringify({ id: 1, rol: 'admin' }))
    render(<AuthProvider><Sonda /></AuthProvider>)
    expect(screen.getByTestId('clave')).toHaveTextContent('ok')

    responder403('cambio_password_obligatorio')
    await expect(api.get('/api/v1/ordenes', 'tok')).rejects.toThrow()

    await waitFor(() => expect(screen.getByTestId('clave')).toHaveTextContent('cambiar'))
    expect(JSON.parse(localStorage.getItem('boxly_usuario')).debe_cambiar_password).toBe(true)
  })

  it('otro 403 no toca al usuario', async () => {
    localStorage.setItem('boxly_usuario', JSON.stringify({ id: 1, rol: 'admin' }))
    render(<AuthProvider><Sonda /></AuthProvider>)
    responder403('suscripcion_solo_lectura')
    await expect(api.get('/api/v1/ordenes', 'tok')).rejects.toThrow()
    expect(screen.getByTestId('clave')).toHaveTextContent('ok')
  })

  it('en modo soporte una foto sin URL no se dibuja rota', () => {
    const historial = [{ id: 1, fecha: '2026-12-01T10:00:00', estado_nuevo: 'ingresado', estado_anterior: null, notas: [] }]
    const imagenes = [
      { id: 5, etapa: 'ingresado', url: null },
      { id: 6, etapa: 'ingresado', url: '/uploads/s/abc.jpg' },
    ]
    render(<LineaDeTiempo historial={historial} imagenes={imagenes} />)
    expect(screen.getByText('Foto oculta en soporte')).toBeInTheDocument()
    expect(screen.getAllByRole('img')).toHaveLength(1)
  })
})
