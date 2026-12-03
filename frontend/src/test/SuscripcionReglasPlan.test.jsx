import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Suscripcion from '@/pages/Suscripcion'
import { ToastProvider } from '@/context/ToastContext'
import { reiniciarSuscripcion } from '@/hooks/useSuscripcion'

const servicio = vi.hoisted(() => ({
  obtener: vi.fn(),
  planes: vi.fn(),
  cambiarPlan: vi.fn(),
  pagos: vi.fn(),
  activarCobro: vi.fn(),
  cancelarCobro: vi.fn(),
}))
vi.mock('@/services/suscripcion', async (importOriginal) => ({
  ...(await importOriginal()),
  suscripcionService: servicio,
}))

const usuarios = vi.hoisted(() => ({ listarPaginado: vi.fn(), eliminar: vi.fn() }))
vi.mock('@/services/usuarios', async (importOriginal) => {
  const original = await importOriginal()
  return { ...original, usuariosService: { ...original.usuariosService, ...usuarios } }
})

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    token: 'tok',
    usuario: { id: 5, nombre: 'Ana', apellido: 'Pérez', rol: 'administrador' },
    autenticado: true,
    cargandoSesion: false,
    logout: vi.fn(),
  }),
  AuthProvider: ({ children }) => children,
}))

const PLANES = [
  { codigo: 'esencial', nombre: 'Esencial', precio_mensual: 35000, max_personal: 2, activo: true,
    funciones: ['gestion'] },
  { codigo: 'pro', nombre: 'Pro', precio_mensual: 79000, max_personal: 10, activo: true,
    funciones: ['gestion', 'whatsapp_automatico'] },
  { codigo: 'profesional', nombre: 'Profesional', precio_mensual: 169000, max_personal: null,
    activo: true, funciones: ['gestion', 'whatsapp_automatico', 'marca_propia'] },
]

function suscripcion(extra = {}) {
  return {
    plan: PLANES[0],
    plan_proximo: null,
    vence_en: '2026-12-23',
    estado: 'al_dia',
    dias_para_vencer: 20,
    cobro_automatico: false,
    personal_activo: 2,
    max_personal: 2,
    proximo_monto: 35000,
    tipo_acceso: 'pago',
    ...extra,
  }
}

function montar() {
  return render(
    <MemoryRouter>
      <ToastProvider>
        <Suscripcion />
      </ToastProvider>
    </MemoryRouter>,
  )
}

describe('Suscripción: el plan elegido rige con el próximo pago', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    reiniciarSuscripcion()
    window.location.hash = ''
    servicio.planes.mockResolvedValue(PLANES)
    servicio.pagos.mockResolvedValue([])
    servicio.obtener.mockResolvedValue(suscripcion())
    servicio.cambiarPlan.mockResolvedValue(suscripcion())
    servicio.activarCobro.mockResolvedValue({ init_point: '#mp-init' })
  })

  it('muestra el plan elegido para el próximo pago y permite volver al actual', async () => {
    servicio.obtener.mockResolvedValue(suscripcion({ plan_proximo: PLANES[1], proximo_monto: 79000 }))
    montar()

    expect(await screen.findByText('Desde tu próximo pago: Pro')).toBeInTheDocument()
    expect(await screen.findByText('Desde tu próximo pago')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Seguir con este plan' }))
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(/se cancela el cambio que tenías elegido/)).toBeInTheDocument()
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Seguir con este plan' }))
    await waitFor(() => expect(servicio.cambiarPlan).toHaveBeenCalledWith('esencial', 'tok'))
  })

  it('la confirmación avisa que el plan nuevo rige desde el próximo pago', async () => {
    montar()
    fireEvent.click((await screen.findAllByRole('button', { name: 'Pasar a este plan' }))[0])
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(/Rige desde tu próximo pago/)).toBeInTheDocument()
  })

  it('sin init_point no navega y avisa', async () => {
    servicio.activarCobro.mockResolvedValue({ init_point: null })
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Activar cobro automático' }))
    expect(await screen.findByText(/Mercado Pago no devolvió el link de pago/)).toBeInTheDocument()
    expect(window.location.hash).toBe('')
    expect(screen.getByRole('button', { name: 'Activar cobro automático' })).not.toBeDisabled()
  })

  it('yendo a Mercado Pago el botón queda deshabilitado (un solo pedido)', async () => {
    montar()
    const boton = await screen.findByRole('button', { name: 'Activar cobro automático' })
    fireEvent.click(boton)
    await waitFor(() => expect(window.location.hash).toBe('#mp-init'))
    fireEvent.click(boton)
    expect(boton).toBeDisabled()
    expect(servicio.activarCobro).toHaveBeenCalledTimes(1)
  })

  it('demo vencida con personal de más: se desactiva desde la confirmación', async () => {
    servicio.obtener.mockResolvedValue(
      suscripcion({ plan: PLANES[1], tipo_acceso: 'demo', estado: 'suspendida',
        dias_para_vencer: -5, personal_activo: 3, max_personal: 10 }),
    )
    usuarios.listarPaginado.mockResolvedValue({
      items: [
        { id: 5, nombre: 'Ana', apellido: 'Pérez', rol: 'administrador', activo: true },
        { id: 7, nombre: 'Mario', apellido: 'Gómez', rol: 'mecanico', activo: true },
        { id: 8, nombre: 'Luz', apellido: 'Díaz', rol: 'recepcion', activo: true },
      ],
      total: 3,
    })
    usuarios.eliminar.mockResolvedValue({})
    montar()

    fireEvent.click(await screen.findByRole('button', { name: 'Elegir Esencial' }))
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByRole('button', { name: 'Seguir con Esencial' })).toBeDisabled()
    // El admin no se ofrece a sí mismo.
    expect(await within(dialogo).findByText(/Mario Gómez/)).toBeInTheDocument()
    expect(within(dialogo).queryByText(/Ana Pérez/)).not.toBeInTheDocument()

    servicio.obtener.mockResolvedValue(
      suscripcion({ plan: PLANES[1], tipo_acceso: 'demo', estado: 'suspendida',
        dias_para_vencer: -5, personal_activo: 2, max_personal: 10 }),
    )
    fireEvent.click(within(dialogo).getAllByRole('button', { name: 'Desactivar' })[0])
    await waitFor(() => expect(usuarios.eliminar).toHaveBeenCalledWith(7, 'tok'))
    await waitFor(() =>
      expect(within(dialogo).getByRole('button', { name: 'Seguir con Esencial' })).not.toBeDisabled(),
    )
  })
})
