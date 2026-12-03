import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Configuracion from '@/pages/Configuracion'
import { TemaProvider } from '@/context/TemaContext'
import { ToastProvider } from '@/context/ToastContext'
import { ZonaSoloLectura } from '@/context/SoloLecturaContext'

const auth = vi.hoisted(() => ({
  usuario: { id: 1, nombre: 'Ana', apellido: 'Gómez', email: 'ana@taller.com', rol: 'recepcion' },
  actualizarSesion: vi.fn((datos) => datos.usuario),
}))

const servicioAuth = vi.hoisted(() => ({ cambiarPassword: vi.fn() }))
vi.mock('@/services/auth', () => ({ authService: servicioAuth }))

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    token: 'tok',
    usuario: auth.usuario,
    autenticado: true,
    cargandoSesion: false,
    actualizarSesion: auth.actualizarSesion,
  }),
}))

vi.mock('@/services/soporte', () => ({
  soporteService: {
    listarAccesos: vi.fn().mockResolvedValue([]),
    crearAcceso: vi.fn(),
    revocarAcceso: vi.fn(),
    listarActividad: vi.fn().mockResolvedValue({ items: [], total: 0 }),
  },
}))

const USUARIO_ADMIN = {
  id: 2,
  nombre: 'Admin',
  apellido: 'Sistema',
  email: 'admin@taller.com',
  rol: 'administrador',
}

function montar() {
  return render(
    <MemoryRouter>
      <TemaProvider>
        <ToastProvider>
          <Configuracion />
        </ToastProvider>
      </TemaProvider>
    </MemoryRouter>,
  )
}

describe('Configuracion', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.className = ''
    auth.usuario = { id: 1, nombre: 'Ana', apellido: 'Gómez', email: 'ana@taller.com', rol: 'recepcion' }
  })

  it('elegir otro tema llama setTema: pone la clase dark y lo guarda', async () => {
    montar()

    fireEvent.click(screen.getByRole('radio', { name: /Oscuro/ }))
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    expect(localStorage.getItem('boxly.tema')).toBe('oscuro')
    expect(await screen.findByText('Preferencia guardada')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('radio', { name: /Claro/ }))
    expect(document.documentElement.classList.contains('dark')).toBe(false)
    expect(localStorage.getItem('boxly.tema')).toBe('claro')
  })

  it('el switch de reducir animaciones agrega la clase y persiste', () => {
    montar()
    const interruptor = screen.getByRole('switch', { name: 'Reducir animaciones' })
    expect(interruptor).toHaveAttribute('aria-checked', 'false')

    fireEvent.click(interruptor)

    expect(document.documentElement.classList.contains('reducir-movimiento')).toBe(true)
    expect(localStorage.getItem('boxly.reducirMovimiento')).toBe('1')
    expect(interruptor).toHaveAttribute('aria-checked', 'true')
  })

  it('elegir texto grande activa la clase y persiste', () => {
    montar()

    fireEvent.click(screen.getByRole('radio', { name: 'Grande' }))

    expect(document.documentElement.classList.contains('texto-grande')).toBe(true)
    expect(localStorage.getItem('boxly.textoGrande')).toBe('1')
    expect(screen.getByRole('radio', { name: 'Grande' })).toHaveAttribute('aria-checked', 'true')
  })

  it('la sección Taller solo aparece para administrador', () => {
    auth.usuario = USUARIO_ADMIN
    montar()

    expect(
      screen.getByRole('button', { name: /Volver a mostrar Primeros pasos/ }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Usuarios' })).toHaveAttribute('href', '/usuarios')
  })

  it('sin rol de administrador no se ve la sección Taller', () => {
    montar()

    expect(
      screen.queryByRole('button', { name: /Volver a mostrar Primeros pasos/ }),
    ).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Usuarios' })).not.toBeInTheDocument()
  })

  it('"Volver a mostrar Primeros pasos" borra la clave y avisa', async () => {
    auth.usuario = USUARIO_ADMIN
    localStorage.setItem('boxly.primerosPasos.oculto', '1')
    montar()

    fireEvent.click(screen.getByRole('button', { name: /Volver a mostrar Primeros pasos/ }))

    expect(localStorage.getItem('boxly.primerosPasos.oculto')).toBeNull()
    expect(await screen.findByText(/primeros pasos vuelven a mostrarse/i)).toBeInTheDocument()
  })

  it('Mi cuenta muestra los datos del usuario en solo lectura', () => {
    montar()

    expect(screen.getByText('Ana')).toBeInTheDocument()
    expect(screen.getByText('Gómez')).toBeInTheDocument()
    expect(screen.getByText('ana@taller.com')).toBeInTheDocument()
    expect(screen.getByText('Recepción')).toBeInTheDocument()
    expect(screen.queryByText(/pedile al administrador del taller/)).not.toBeInTheDocument()
  })

  it('cambia la clave propia y guarda la sesión nueva', async () => {
    const sesion = { access_token: 'nuevo', usuario: { ...auth.usuario } }
    servicioAuth.cambiarPassword.mockResolvedValue(sesion)
    montar()

    fireEvent.change(screen.getByLabelText('Contraseña actual'), { target: { value: 'Vieja1234' } })
    fireEvent.change(screen.getByLabelText('Contraseña nueva'), { target: { value: 'Nueva5678' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña nueva'), { target: { value: 'Nueva5678' } })
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }))

    expect(await screen.findByText(/Contraseña cambiada/)).toBeInTheDocument()
    expect(servicioAuth.cambiarPassword).toHaveBeenCalledWith(
      { password_actual: 'Vieja1234', password_nueva: 'Nueva5678' },
      'tok',
    )
    expect(auth.actualizarSesion).toHaveBeenCalledWith(sesion)
  })

  it('valida la clave nueva antes de llamar al servidor', () => {
    servicioAuth.cambiarPassword.mockReset()
    montar()
    fireEvent.change(screen.getByLabelText('Contraseña actual'), { target: { value: 'Vieja1234' } })
    fireEvent.change(screen.getByLabelText('Contraseña nueva'), { target: { value: 'sololetras' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña nueva'), { target: { value: 'otra' } })
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }))

    expect(screen.getByText('La contraseña debe combinar letras y números.')).toBeInTheDocument()
    expect(screen.getByText('Las contraseñas no coinciden.')).toBeInTheDocument()
    expect(servicioAuth.cambiarPassword).not.toHaveBeenCalled()
  })
})

describe('Configuracion en solo lectura', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.className = ''
    auth.usuario = { id: 1, nombre: 'Ana', apellido: 'Gómez', email: 'ana@taller.com', rol: 'recepcion' }
  })

  it('las preferencias de este dispositivo siguen andando: no escriben en el servidor', () => {
    auth.usuario = USUARIO_ADMIN
    render(
      <MemoryRouter>
        <TemaProvider>
          <ToastProvider>
            <ZonaSoloLectura activo>
              <Configuracion />
            </ZonaSoloLectura>
          </ToastProvider>
        </TemaProvider>
      </MemoryRouter>,
    )

    expect(screen.getByRole('radio', { name: /Oscuro/ })).toBeEnabled()
    expect(screen.getByRole('switch', { name: 'Reducir animaciones' })).toBeEnabled()
    screen.getAllByRole('radio').forEach((opcion) => expect(opcion).toBeEnabled())
    expect(screen.getByRole('button', { name: /Primeros pasos/i })).toBeEnabled()

    fireEvent.click(screen.getByRole('switch', { name: 'Reducir animaciones' }))
    expect(document.documentElement).toHaveClass('reducir-movimiento')
  })
})
