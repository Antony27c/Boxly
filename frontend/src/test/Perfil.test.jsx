import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Perfil from '@/pages/Perfil'
import { ToastProvider } from '@/context/ToastContext'

const auth = vi.hoisted(() => ({
  usuario: null,
  actualizarUsuario: vi.fn(),
  actualizarSesion: vi.fn((datos) => datos.usuario),
  logout: vi.fn(),
}))
const servicio = vi.hoisted(() => ({
  actualizarPerfil: vi.fn(),
  solicitarCambioEmail: vi.fn(),
  cambiarPassword: vi.fn(),
}))

vi.mock('@/services/auth', () => ({ authService: servicio }))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    token: 'tok',
    usuario: auth.usuario,
    autenticado: true,
    cargandoSesion: false,
    actualizarUsuario: auth.actualizarUsuario,
    actualizarSesion: auth.actualizarSesion,
    logout: auth.logout,
  }),
}))

const ANA = { id: 1, nombre: 'Ana', apellido: 'Gómez', email: 'ana@taller.com', rol: 'recepcion' }

function montar() {
  return render(
    <MemoryRouter>
      <ToastProvider>
        <Perfil />
      </ToastProvider>
    </MemoryRouter>,
  )
}

function abrir(boton) {
  fireEvent.click(screen.getByRole('button', { name: boton }))
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
}
const abrirClave = () => abrir('Cambiar contraseña')
const abrirCorreo = () => abrir('Cambiar correo')

describe('Perfil: todos los roles lo ven completo', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it.each([
    ['superadmin', 'Superadmin'],
    ['administrador', 'Administrador'],
    ['recepcion', 'Recepción'],
    ['mecanico', 'Mecánico'],
    ['cliente', 'Cliente'],
  ])('%s: datos, correo, contraseña y sesiones', (rol, etiqueta) => {
    auth.usuario = { ...ANA, rol }
    montar()

    expect(screen.getByRole('heading', { name: 'Mi perfil' })).toBeInTheDocument()
    expect(screen.getByText(etiqueta)).toBeInTheDocument()
    expect(screen.getByLabelText('Nombre')).toHaveValue('Ana')
    expect(screen.getByLabelText('Apellido')).toHaveValue('Gómez')
    expect(screen.getByText('ana@taller.com')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cambiar correo' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cambiar contraseña' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cerrar sesión en todos los dispositivos' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Apariencia y accesibilidad/ })).toHaveAttribute('href', '/configuracion')
  })
})

describe('Perfil: datos personales', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.usuario = ANA
  })

  it('guarda con strip, actualiza el AuthContext sin recargar y avisa', async () => {
    const actualizado = { ...ANA, nombre: 'Anita', apellido: 'Pérez' }
    servicio.actualizarPerfil.mockResolvedValue(actualizado)
    montar()

    const guardar = screen.getByRole('button', { name: 'Guardar datos' })
    expect(guardar).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Nombre'), { target: { value: '  Anita ' } })
    fireEvent.change(screen.getByLabelText('Apellido'), { target: { value: 'Pérez' } })
    fireEvent.click(guardar)

    expect(await screen.findByText('Datos guardados')).toBeInTheDocument()
    expect(servicio.actualizarPerfil).toHaveBeenCalledWith({ nombre: 'Anita', apellido: 'Pérez' }, 'tok')
    expect(auth.actualizarUsuario).toHaveBeenCalledWith(actualizado)
  })

  it('valida vacío y más de 80 caracteres antes de llamar al servidor', () => {
    montar()
    fireEvent.change(screen.getByLabelText('Nombre'), { target: { value: '   ' } })
    fireEvent.change(screen.getByLabelText('Apellido'), { target: { value: 'x'.repeat(81) } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar datos' }))

    expect(screen.getByText('Ingresá tu nombre.')).toBeInTheDocument()
    expect(screen.getByText('Máximo 80 caracteres.')).toBeInTheDocument()
    expect(servicio.actualizarPerfil).not.toHaveBeenCalled()
  })

  it('muestra el error del servidor', async () => {
    servicio.actualizarPerfil.mockRejectedValue(new Error('El modo soporte es de solo lectura'))
    montar()
    fireEvent.change(screen.getByLabelText('Nombre'), { target: { value: 'Otro' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar datos' }))

    expect(await screen.findByText('El modo soporte es de solo lectura')).toBeInTheDocument()
    expect(auth.actualizarUsuario).not.toHaveBeenCalled()
  })
})

describe('Perfil: cambio de correo', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.usuario = ANA
  })

  function completar(email, password) {
    fireEvent.change(screen.getByLabelText('Correo nuevo'), { target: { value: email } })
    const formulario = screen.getByLabelText('Correo nuevo').closest('form')
    fireEvent.change(within(formulario).getByLabelText('Contraseña actual'), { target: { value: password } })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar enlace de confirmación' }))
  }

  it('pide el cambio con la contraseña actual y muestra la respuesta del servidor', async () => {
    servicio.solicitarCambioEmail.mockResolvedValue({ detail: 'Si el correo puede usarse, te enviamos un enlace.' })
    montar()
    abrirCorreo()
    completar(' nuevo@taller.com ', 'Clave1234')

    expect(await screen.findByText(/te enviamos un enlace/)).toBeInTheDocument()
    expect(servicio.solicitarCambioEmail).toHaveBeenCalledWith(
      { email_nuevo: 'nuevo@taller.com', password_actual: 'Clave1234' },
      'tok',
    )
    // El correo no cambia hasta confirmarlo: la sesión y el usuario quedan igual.
    expect(auth.actualizarUsuario).not.toHaveBeenCalled()
    expect(screen.getByLabelText('Correo nuevo')).toHaveValue('')
  })

  it('rechaza un correo inválido, el mismo correo y la falta de contraseña', () => {
    montar()
    abrirCorreo()
    completar('no-es-correo', '')
    expect(screen.getByText('Ingresá un correo válido.')).toBeInTheDocument()
    expect(screen.getByText('Ingresá tu contraseña actual.')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Correo nuevo'), { target: { value: 'ANA@taller.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar enlace de confirmación' }))
    expect(screen.getByText('Ese ya es el correo de tu cuenta.')).toBeInTheDocument()
    expect(servicio.solicitarCambioEmail).not.toHaveBeenCalled()
  })

  it('muestra el error del servidor (contraseña incorrecta, 502…)', async () => {
    servicio.solicitarCambioEmail.mockRejectedValue(new Error('La contraseña actual no es correcta.'))
    montar()
    abrirCorreo()
    completar('nuevo@taller.com', 'Equivocada1')
    expect(await screen.findByText('La contraseña actual no es correcta.')).toBeInTheDocument()
  })
})

describe('Perfil: contraseña y sesiones', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.usuario = ANA
  })

  it('cambia la clave propia y guarda la sesión nueva', async () => {
    const sesion = { access_token: 'nuevo', usuario: { ...ANA } }
    servicio.cambiarPassword.mockResolvedValue(sesion)
    montar()
    abrirClave()

    const formulario = screen.getByLabelText('Contraseña nueva').closest('form')
    fireEvent.change(within(formulario).getByLabelText('Contraseña actual'), { target: { value: 'Vieja1234' } })
    fireEvent.change(screen.getByLabelText('Contraseña nueva'), { target: { value: 'Nueva5678' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña nueva'), { target: { value: 'Nueva5678' } })
    fireEvent.click(within(formulario).getByRole('button', { name: 'Cambiar contraseña' }))

    expect(await screen.findByText(/Contraseña cambiada/)).toBeInTheDocument()
    expect(servicio.cambiarPassword).toHaveBeenCalledWith(
      { password_actual: 'Vieja1234', password_nueva: 'Nueva5678' },
      'tok',
    )
    expect(auth.actualizarSesion).toHaveBeenCalledWith(sesion)
  })

  it('valida la clave nueva antes de llamar al servidor', () => {
    montar()
    abrirClave()
    const formulario = screen.getByLabelText('Contraseña nueva').closest('form')
    fireEvent.change(within(formulario).getByLabelText('Contraseña actual'), { target: { value: 'Vieja1234' } })
    fireEvent.change(screen.getByLabelText('Contraseña nueva'), { target: { value: 'sololetras' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña nueva'), { target: { value: 'otra' } })
    fireEvent.click(within(formulario).getByRole('button', { name: 'Cambiar contraseña' }))

    expect(screen.getByText('La contraseña debe combinar letras y números.')).toBeInTheDocument()
    expect(screen.getByText('Las contraseñas no coinciden.')).toBeInTheDocument()
    expect(servicio.cambiarPassword).not.toHaveBeenCalled()
  })

  it('cerrar en todos los dispositivos avisa que también cierra esta sesión y pide confirmar', async () => {
    montar()
    expect(screen.getByText(/También se cierra la de este dispositivo/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión en todos los dispositivos' }))
    expect(auth.logout).not.toHaveBeenCalled()
    expect(screen.getByText(/incluida la de este dispositivo/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Cerrar todas las sesiones' }))
    await waitFor(() => expect(auth.logout).toHaveBeenCalledTimes(1))
  })

  it('cancelar la confirmación no cierra nada', () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión en todos los dispositivos' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(auth.logout).not.toHaveBeenCalled()
  })
})

describe('Perfil: formularios sensibles plegados', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.usuario = ANA
  })

  it('empiezan plegados: sin campos ni errores', () => {
    montar()
    expect(screen.queryByLabelText('Contraseña actual')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Contraseña nueva')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Correo nuevo')).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    const boton = screen.getByRole('button', { name: 'Cambiar contraseña' })
    expect(boton).toHaveAttribute('aria-expanded', 'false')
    expect(boton).toHaveAttribute('aria-controls')
  })

  it('botón, advertencia y Cancelar dejan todo plegado', () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }))
    const dialogo = screen.getByRole('dialog')
    expect(within(dialogo).getByText(/pedir tu contraseña actual/)).toBeInTheDocument()
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Contraseña actual')).not.toBeInTheDocument()
  })

  it('Escape cancela la advertencia', () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }))
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Contraseña actual')).not.toBeInTheDocument()
  })

  it('Continuar despliega y enfoca la contraseña actual', () => {
    montar()
    abrirClave()
    expect(screen.getByLabelText('Contraseña actual')).toHaveFocus()
    expect(screen.getByLabelText('Contraseña nueva')).toBeInTheDocument()
  })

  it('Cancelar del formulario pliega y limpia campos y errores', () => {
    montar()
    abrirClave()
    fireEvent.change(screen.getByLabelText('Contraseña actual'), { target: { value: 'algo' } })
    const formulario = screen.getByLabelText('Contraseña nueva').closest('form')
    fireEvent.click(within(formulario).getByRole('button', { name: 'Cambiar contraseña' }))
    expect(screen.getByText('Elegí una contraseña nueva.')).toBeInTheDocument()

    fireEvent.click(within(formulario).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByLabelText('Contraseña actual')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cambiar contraseña' })).toHaveFocus()

    abrirClave()
    expect(screen.getByLabelText('Contraseña actual')).toHaveValue('')
    expect(screen.queryByText('Elegí una contraseña nueva.')).not.toBeInTheDocument()
  })

  it('al guardar bien se pliega solo y avisa', async () => {
    servicio.cambiarPassword.mockResolvedValue({ access_token: 'n', usuario: { ...ANA } })
    montar()
    abrirClave()
    fireEvent.change(screen.getByLabelText('Contraseña actual'), { target: { value: 'Vieja1234' } })
    fireEvent.change(screen.getByLabelText('Contraseña nueva'), { target: { value: 'Nueva5678' } })
    fireEvent.change(screen.getByLabelText('Repetí la contraseña nueva'), { target: { value: 'Nueva5678' } })
    fireEvent.click(
      within(screen.getByLabelText('Contraseña nueva').closest('form')).getByRole('button', {
        name: 'Cambiar contraseña',
      }),
    )
    expect(await screen.findByText(/Contraseña cambiada/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Contraseña nueva')).not.toBeInTheDocument()
  })

  it('correo: advertencia, Cancelar y Continuar enfocan donde corresponde', () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Cambiar correo' }))
    const dialogo = screen.getByRole('dialog')
    expect(within(dialogo).getByText(/correo actual sigue valiendo/)).toBeInTheDocument()
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByLabelText('Correo nuevo')).not.toBeInTheDocument()

    abrirCorreo()
    expect(screen.getByLabelText('Correo nuevo')).toHaveFocus()
    fireEvent.change(screen.getByLabelText('Correo nuevo'), { target: { value: 'x@y.com' } })
    const formulario = screen.getByLabelText('Correo nuevo').closest('form')
    fireEvent.click(within(formulario).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByLabelText('Correo nuevo')).not.toBeInTheDocument()
    abrirCorreo()
    expect(screen.getByLabelText('Correo nuevo')).toHaveValue('')
  })
})
