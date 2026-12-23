import { fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import MarcaTaller from '@/components/superadmin/MarcaTaller'
import Logo from '@/components/ui/Logo'
import { ToastProvider } from '@/context/ToastContext'
import useMarcaCliente from '@/hooks/useMarcaCliente'
import { contraste, paleta } from '@/lib/marca'

const servicio = vi.hoisted(() => ({
  obtener: vi.fn(),
  cambiarColor: vi.fn(),
  subirLogo: vi.fn(),
  quitarLogo: vi.fn(),
}))
vi.mock('@/services/taller', () => ({ tallerService: servicio }))
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ token: 'tok' }) }))

const TALLER = { nombre: 'El Pistón', marca_disponible: true, marca_color: null, marca_logo_url: null }
const acento = () => document.documentElement.style.getPropertyValue('--c-amber')
const rgb = (texto) => texto.split(' ').map(Number)

afterEach(() => vi.clearAllMocks())

describe('paleta', () => {
  it('todos los textos se leen con cualquier color, en claro y oscuro', () => {
    const colores = ['#ffffff', '#000000', '#ffeb3b', '#c62828', '#2563eb', '#808080', '#7a7a7a', '#00ff00', '#ff00ff']
    for (const oscuro of [false, true]) {
      const fondo = oscuro ? [38, 42, 49] : [241, 242, 244]
      for (const color of colores) {
        const p = paleta(color, oscuro)
        const tenue = fondo.map((c, i) => c + (rgb(p['--c-amber'])[i] - c) * 0.15)
        const caso = `${color} ${oscuro ? 'oscuro' : 'claro'}`
        expect(contraste(rgb(p['--c-amber-texto']), fondo), caso).toBeGreaterThanOrEqual(4.5)
        expect(contraste(rgb(p['--c-amber-texto']), tenue), caso).toBeGreaterThanOrEqual(4.45)
        expect(contraste(rgb(p['--c-amber']), rgb(p['--c-sobre-amber'])), caso).toBeGreaterThanOrEqual(4.5)
        expect(contraste(rgb(p['--c-amber-soft']), rgb(p['--c-sobre-amber'])), caso).toBeGreaterThanOrEqual(4.5)
      }
    }
  })
})

describe('useMarcaCliente', () => {
  it('pone el color y lo saca al salir', async () => {
    servicio.obtener.mockResolvedValue({ ...TALLER, marca_color: '#c62828', marca_logo_url: '/api/v1/publico/logos/a.png' })
    const { result, unmount } = renderHook(() => useMarcaCliente(true))
    await waitFor(() => expect(result.current?.nombre).toBe('El Pistón'))
    expect(result.current.logo).toMatch(/\/api\/v1\/publico\/logos\/a\.png$/)
    expect(acento()).toBe('198 40 40')
    unmount()
    expect(acento()).toBe('')
  })

  it('para el personal no pide nada, y sin marca queda Boxly', async () => {
    expect(renderHook(() => useMarcaCliente(false)).result.current).toBeNull()
    expect(servicio.obtener).not.toHaveBeenCalled()
    servicio.obtener.mockResolvedValue(TALLER)
    const { result } = renderHook(() => useMarcaCliente(true))
    await waitFor(() => expect(servicio.obtener).toHaveBeenCalled())
    expect(result.current).toBeNull()
    expect(acento()).toBe('')
  })
})

it('el logo muestra el taller en lugar de Boxly', () => {
  render(<Logo marca={{ nombre: 'El Pistón', logo: '/l.png' }} />)
  expect(screen.getByText('El Pistón')).toBeInTheDocument()
  expect(screen.queryByAltText('Boxly')).not.toBeInTheDocument()
})

describe('MarcaTaller', () => {
  const montar = (extra) =>
    render(
      <ToastProvider>
        <MarcaTaller taller={{ ...TALLER, ...extra }} />
      </ToastProvider>,
    )

  it('valida y guarda el color', async () => {
    servicio.cambiarColor.mockResolvedValue({ ...TALLER, marca_color: '#c62828' })
    montar()
    const guardar = screen.getByRole('button', { name: 'Guardar color' })
    fireEvent.change(screen.getByLabelText('Color'), { target: { value: 'rojo' } })
    expect(guardar).toBeDisabled()
    expect(screen.getByText('Usá el formato #rrggbb.')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Color'), { target: { value: '#C62828' } })
    fireEvent.click(guardar)
    await waitFor(() => expect(servicio.cambiarColor).toHaveBeenCalledWith('#C62828', 'tok'))
    expect(await screen.findByRole('button', { name: 'Usar el de Boxly' })).toBeInTheDocument()
  })

  it('sube el logo, rechaza otros archivos y lo quita', async () => {
    servicio.subirLogo.mockResolvedValue({ ...TALLER, marca_logo_url: '/l.png' })
    servicio.quitarLogo.mockResolvedValue(TALLER)
    montar()
    const entrada = screen.getByLabelText('Archivo del logo')
    fireEvent.change(entrada, { target: { files: [new File(['x'], 'l.svg', { type: 'image/svg+xml' })] } })
    expect(screen.getByText(/JPG, PNG o WebP de hasta 5 MB/)).toBeInTheDocument()
    expect(servicio.subirLogo).not.toHaveBeenCalled()

    const logo = new File(['x'], 'l.png', { type: 'image/png' })
    fireEvent.change(entrada, { target: { files: [logo] } })
    await waitFor(() => expect(servicio.subirLogo).toHaveBeenCalledWith(logo, 'tok'))
    fireEvent.click(await screen.findByRole('button', { name: 'Quitar' }))
    await waitFor(() => expect(servicio.quitarLogo).toHaveBeenCalledWith('tok'))
    expect(await screen.findByRole('button', { name: 'Subir logo' })).toBeInTheDocument()
  })
})
