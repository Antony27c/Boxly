import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import FormCambioClave from '@/components/cuenta/FormCambioClave'
import FormularioUsuario from '@/components/admin/FormularioUsuario'
import ActivarCuenta from '@/pages/ActivarCuenta'
import Login from '@/pages/Login'

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ token: 't', login: vi.fn(), actualizarSesion: vi.fn() }),
}))
vi.mock('@/services/auth', () => ({
  authService: {
    activacionInfo: vi.fn().mockResolvedValue({
      nombre: 'Juan', apellido: 'Perez', email: 'juan@x.com', dni: '•••678',
    }),
  },
}))

function ojitos() {
  return screen.getAllByRole('button', { name: 'Mostrar contraseña' })
}

describe('El ojito está en todos los campos de contraseña', () => {
  it('Login', () => {
    render(<MemoryRouter><Login /></MemoryRouter>)
    expect(ojitos()).toHaveLength(1)
  })

  it('cambio de contraseña: actual, nueva y repetida', () => {
    render(<FormCambioClave />)
    expect(ojitos()).toHaveLength(3)
  })

  it('activar cuenta: contraseña y repetida', async () => {
    render(<MemoryRouter initialEntries={['/activar#token=abc.def']}><ActivarCuenta /></MemoryRouter>)
    await screen.findByText('Juan Perez')
    expect(ojitos()).toHaveLength(2)
  })

  it('formulario de usuario (alta y edición)', () => {
    const props = { onGuardar: vi.fn(), onCancelar: vi.fn(), rolesPermitidos: ['recepcion'] }
    const { unmount } = render(<FormularioUsuario {...props} />)
    expect(ojitos()).toHaveLength(1)
    unmount()
    render(<FormularioUsuario {...props} usuario={{ id: 1, nombre: 'Ana', apellido: 'Gomez', email: 'a@x.com', rol: 'recepcion', activo: true }} />)
    expect(ojitos()).toHaveLength(1)
  })
})
