import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import PresupuestoOrden from '@/components/ordenes/PresupuestoOrden'
import PresupuestoPortal from '@/components/portal/PresupuestoPortal'

const servicio = vi.hoisted(() => ({
  listar: vi.fn(),
  enviar: vi.fn(),
  anular: vi.fn(),
  marcarVisto: vi.fn(),
  anotarRespuesta: vi.fn(),
  responder: vi.fn(),
  consultar: vi.fn(),
}))
const sesion = vi.hoisted(() => ({ rol: 'recepcion' }))

vi.mock('@/services/presupuestos', async (importOriginal) => ({
  ...(await importOriginal()),
  presupuestosService: servicio,
}))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ token: 'tok', usuario: { id: 1, rol: sesion.rol } }),
}))

const PRESUPUESTO = {
  id: 4,
  orden_id: 7,
  numero: 1,
  estado: 'enviado',
  por_partes: true,
  enviado_en: '2027-01-02T13:00:00Z',
  consulta: null,
  consultado_en: null,
  respondido_en: null,
  respondido_por_nombre: null,
  medio: null,
  visto: false,
  total: '700.00',
  total_aceptado: null,
  items: [
    {
      id: 1, descripcion: 'Pastillas', cantidad: 2, precio_unitario: '100.00', subtotal: '200.00',
      aceptado: null, fotos: [{ id: 9, url: '/uploads/f.png' }],
    },
    {
      id: 2, descripcion: 'Amortiguadores', cantidad: 1, precio_unitario: '500.00', subtotal: '500.00',
      aceptado: null, fotos: [],
    },
  ],
}

beforeEach(() => {
  vi.clearAllMocks()
  sesion.rol = 'recepcion'
  Object.values(servicio).forEach((funcion) => funcion.mockResolvedValue({}))
  servicio.listar.mockResolvedValue([])
})

describe('el cliente responde su presupuesto', () => {
  const onCambio = vi.fn()
  const montar = (extra) =>
    render(<PresupuestoPortal presupuestos={[{ ...PRESUPUESTO, ...extra }]} onCambio={onCambio} />)
  const elegir = (trabajo, opcion) =>
    fireEvent.click(within(screen.getByRole('group', { name: trabajo })).getByLabelText(opcion))

  it('acepta unos trabajos y otros no, y confirma antes de enviar', async () => {
    montar()
    expect(screen.getByAltText('Foto 1 de Pastillas')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Falta decidir 2 de 2' })).toBeDisabled()
    elegir('Pastillas', 'No acepto')
    elegir('Amortiguadores', 'Acepto')
    fireEvent.click(screen.getByRole('button', { name: 'Enviar mi respuesta' }))

    const dialogo = await screen.findByRole('dialog')
    expect(dialogo).toHaveTextContent(/Aceptás 1 de 2 trabajos por \$\s?500/)
    expect(servicio.responder).not.toHaveBeenCalled()
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Sí, enviar' }))
    await waitFor(() =>
      expect(servicio.responder).toHaveBeenCalledWith(
        7, 4, [{ item_id: 1, acepta: false }, { item_id: 2, acepta: true }], 'tok',
      ),
    )
    await waitFor(() => expect(onCambio).toHaveBeenCalled())
  })

  it('en Box se acepta o se rechaza completo', async () => {
    montar({ por_partes: false })
    expect(screen.queryByRole('radio')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Acepto' }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Sí, enviar' }))
    await waitFor(() => expect(servicio.responder.mock.calls[0][2].every((d) => d.acepta)).toBe(true))
  })

  it('si el servidor lo rechaza, el motivo queda a la vista', async () => {
    servicio.responder.mockRejectedValue(new Error('El taller anuló este presupuesto.'))
    montar({ por_partes: false })
    fireEvent.click(screen.getByRole('button', { name: 'No acepto' }))
    const dialogo = await screen.findByRole('dialog')
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Sí, enviar' }))
    expect(await within(dialogo).findByText('El taller anuló este presupuesto.')).toBeInTheDocument()
  })

  it('manda una duda', async () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Tengo una duda' }))
    fireEvent.change(screen.getByLabelText('¿Qué querés preguntar?'), { target: { value: '¿Es urgente?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar pregunta' }))
    await waitFor(() => expect(servicio.consultar).toHaveBeenCalledWith(7, 4, '¿Es urgente?', 'tok'))
  })
})

describe('el taller maneja el presupuesto', () => {
  const LINEA = { id: 1, descripcion: 'Pastillas', precio_unitario: '100.00', presupuesto: null }
  const montar = (lineas = [LINEA], props = {}) =>
    render(
      <MemoryRouter>
        <PresupuestoOrden orden={{ id: 7 }} lineas={lineas} editable onCambio={vi.fn()} {...props} />
      </MemoryRouter>,
    )

  it('se envía cuando todo tiene precio', async () => {
    const { unmount } = montar([{ ...LINEA, precio_unitario: null }])
    expect(await screen.findByRole('button', { name: 'Enviar presupuesto' })).toBeDisabled()
    unmount()
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Enviar presupuesto' }))
    await waitFor(() => expect(servicio.enviar).toHaveBeenCalledWith(7, 'tok'))
  })

  it('no ofrece enviar si no hay trabajos nuevos ni con uno esperando', async () => {
    servicio.listar.mockResolvedValue([PRESUPUESTO])
    montar()
    expect(await screen.findByText('Espera respuesta')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Enviar presupuesto' })).not.toBeInTheDocument()
  })

  it('anota lo que el cliente dijo en el taller', async () => {
    servicio.listar.mockResolvedValue([PRESUPUESTO])
    montar()
    fireEvent.click(await screen.findByRole('button', { name: 'Anotar respuesta' }))
    const dialogo = await screen.findByRole('dialog')
    fireEvent.change(within(dialogo).getByLabelText('¿Cómo respondió?'), { target: { value: 'local' } })
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Acepta todo' }))
    await waitFor(() =>
      expect(servicio.anotarRespuesta).toHaveBeenCalledWith(
        7, 4, { medio: 'local', decisiones: [{ item_id: 1, acepta: true }, { item_id: 2, acepta: true }] }, 'tok',
      ),
    )
  })

  it('una duda se ve y se marca como vista', async () => {
    servicio.listar.mockResolvedValue([{ ...PRESUPUESTO, consulta: '¿Es urgente?' }])
    montar()
    expect(await screen.findByText(/¿Es urgente\?/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Ya lo vi' }))
    await waitFor(() => expect(servicio.marcarVisto).toHaveBeenCalledWith(7, 4, 'tok'))
  })

  it('el mecánico lo mira sin botones ni montos', async () => {
    sesion.rol = 'mecanico'
    servicio.listar.mockResolvedValue([
      {
        ...PRESUPUESTO,
        total: null,
        items: PRESUPUESTO.items.map((item) => ({ ...item, precio_unitario: null, subtotal: null })),
      },
    ])
    const { container } = montar()
    expect(await screen.findByText('Espera respuesta')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(container).not.toHaveTextContent('$')
  })
})
