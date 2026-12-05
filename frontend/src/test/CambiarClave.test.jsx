import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CambiarClave from '@/pages/CambiarClave'
import GuardiaClave from '@/routes/GuardiaClave'

const auth = vi.hoisted(() => ({
  usuario: null,
  logout: vi.fn(),
  actualizarSesion: vi.fn(),
}))

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ token: 'tok', usuario: auth.usuario, logout: auth.logout,
    actualizarSesion: auth.actualizarSesion }),
}))

const servicioAuth = vi.hoisted(() => ({ cambiarPassword: vi.fn() }))
vi.mock('@/services/auth', () => ({ authService: servicioAuth }))

const ADMIN = { id: 5, nombre: 'Nora', apellido: 'Nueva', rol: 'administrador' }

function montar(ruta = '/hoy') {
  return render(
    <MemoryRouter initialEntries={[ruta]}>
      <Routes>
        <Route path="/cambiar-clave" element={<CambiarClave />} />
        <Route element={<GuardiaClave />}>
          <Route path="/hoy" element={<p>Pantalla Hoy</p>} />
          <Route path="/clientes" element={<p>Pantalla Clientes</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe('Cambio de clave obligatorio', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('con una clave temporal cualquier pantalla privada lleva a cambiar la clave', () => {
    auth.usuario = { ...ADMIN, debe_cambiar_password: true }
    montar('/clientes')
    expect(screen.getByRole('heading', { name: 'Elegí tu contraseña' })).toBeInTheDocument()
    expect(screen.getByText(/Entraste con una contraseña temporal/)).toBeInTheDocument()
    expect(screen.queryByText('Pantalla Clientes')).not.toBeInTheDocument()
  })

  it('muestra el formulario directo, sin plegar ni advertencia', () => {
    auth.usuario = { ...ADMIN, debe_cambiar_password: true }
    montar('/cambiar-clave')
    expect(screen.getByLabelText('Contraseña actual')).toBeInTheDocument()
    expect(screen.getByLabelText('Contraseña nueva')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancelar' })).not.toBeInTheDocument()
  })

  it('sin la marca la guardia deja pasar', () => {
    auth.usuario = { ...ADMIN, debe_cambiar_password: false }
    montar('/clientes')
    expect(screen.getByText('Pantalla Clientes')).toBeInTheDocument()
  })

  it('después de cambiarla entra a su inicio', async () => {
    auth.usuario = { ...ADMIN, debe_cambiar_password: true }
    const sesion = { access_token: 'nuevo', usuario: { ...ADMIN, debe_cambiar_password: false } }
    servicioAuth.cambiarPassword.mockResolvedValue(sesion)
    auth.actualizarSesion.mockImplementation((datos) => {
      auth.usuario = datos.usuario
      return datos.usuario
    })
    montar('/clientes')

    fireEvent.change(screen.getByLabelText('Contraseña actual'), { target: { value: 'Temp1234abcd' } })
    fireEvent.change(screen.getByLabelText('Contraseña nueva'), { target: { value: 'MiClave2026' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña nueva'), { target: { value: 'MiClave2026' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar y seguir' }))

    expect(await screen.findByText('Pantalla Hoy')).toBeInTheDocument()
    expect(auth.actualizarSesion).toHaveBeenCalledWith(sesion)
  })

  it('la clave actual equivocada muestra el error del servidor', async () => {
    auth.usuario = { ...ADMIN, debe_cambiar_password: true }
    servicioAuth.cambiarPassword.mockRejectedValue(new Error('La contraseña actual no es correcta.'))
    montar('/cambiar-clave')

    fireEvent.change(screen.getByLabelText('Contraseña actual'), { target: { value: 'Mala1234' } })
    fireEvent.change(screen.getByLabelText('Contraseña nueva'), { target: { value: 'MiClave2026' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña nueva'), { target: { value: 'MiClave2026' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar y seguir' }))

    expect(await screen.findByText('La contraseña actual no es correcta.')).toBeInTheDocument()
    expect(auth.actualizarSesion).not.toHaveBeenCalled()
  })

  it('puede salir sin cambiarla', () => {
    auth.usuario = { ...ADMIN, debe_cambiar_password: true }
    montar('/cambiar-clave')
    fireEvent.click(screen.getByRole('button', { name: 'Salir' }))
    expect(auth.logout).toHaveBeenCalled()
  })
})
