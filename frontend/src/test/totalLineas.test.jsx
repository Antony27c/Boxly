import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import DetallesOrden from '@/components/ordenes/DetallesOrden'
import { sumarLineas } from '@/components/ordenes/useTotalLineas'
import { pesos } from '@/utils/formato'

// pesos() separa con espacio duro; Testing Library compara el texto ya normalizado.
const monto = (valor) => pesos(valor).replace(/\s/g, ' ')

const ordenes = vi.hoisted(() => ({ detalles: vi.fn() }))

vi.mock('@/services/ordenes', async (importOriginal) => ({
  ...(await importOriginal()),
  ordenesService: ordenes,
}))
vi.mock('@/services/repuestos', () => ({ repuestosService: { listar: vi.fn().mockResolvedValue([]) } }))
vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ token: 'tok', usuario: { id: 1, rol: 'administrador' }, autenticado: true }),
}))

const COTIZADA = { id: 1, descripcion: 'Pastillas', repuesto_id: 4, cantidad: 2, precio_unitario: 10000, subtotal: 20000 }
const MANO_DE_OBRA = { id: 2, descripcion: 'Mano de obra', repuesto_id: null, cantidad: 1, precio_unitario: 5000, subtotal: '5000.00' }
// El backend manda subtotal null en las líneas a cotizar; si alguna trajera un
// valor (dato viejo o futuro), tampoco tiene que sumar: no se cobra.
const A_COTIZAR = { id: 3, descripcion: 'Revisión', repuesto_id: null, cantidad: 1, precio_unitario: null, a_cotizar: true, subtotal: 999 }

describe('Total de las líneas de la orden', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('sumarLineas suma solo las líneas cotizadas', () => {
    expect(sumarLineas([COTIZADA, MANO_DE_OBRA, A_COTIZAR])).toBe(25000)
    expect(sumarLineas(null)).toBe(0)
  })

  it('el detalle de la orden muestra el mismo total que precarga el cobro', async () => {
    const lineas = [COTIZADA, MANO_DE_OBRA, A_COTIZAR]
    ordenes.detalles.mockResolvedValue(lineas)
    render(<DetallesOrden orden={{ id: 7, estado: 'En diagnóstico' }} />)

    expect(await screen.findByText('Total parcial · 1 a cotizar')).toBeInTheDocument()
    expect(screen.getByText(monto(sumarLineas(lineas)))).toBeInTheDocument()
    expect(screen.getByText(monto(25000))).toBeInTheDocument()
  })
})
