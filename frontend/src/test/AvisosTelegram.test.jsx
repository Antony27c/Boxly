import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AvisosTelegram from '@/components/portal/AvisosTelegram'

const telegram = vi.hoisted(() => ({ estado: vi.fn(), crearEnlace: vi.fn(), desactivar: vi.fn() }))

vi.mock('@/services/portal', () => ({ telegramService: telegram }))
vi.mock('@/context/AuthContext', () => ({ useAuth: () => ({ token: 'tok' }) }))

const URL_BOT = 'https://t.me/BoxlyBot?start=abc'

describe('Avisos por Telegram en el portal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    telegram.crearEnlace.mockResolvedValue({ url: URL_BOT })
    telegram.desactivar.mockResolvedValue({})
  })

  it.each([
    ['el taller no los tiene', () => telegram.estado.mockResolvedValue({ disponible: false, vinculado: false })],
    ['falla la consulta', () => telegram.estado.mockRejectedValue(new Error('caído'))],
  ])('no muestra nada si %s', async (_, preparar) => {
    preparar()
    const { container } = render(<AvisosTelegram />)
    await waitFor(() => expect(telegram.estado).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
  })

  it('da el enlace al bot y se entera sola al volver de Telegram', async () => {
    telegram.estado.mockResolvedValueOnce({ disponible: true, vinculado: false })
    telegram.estado.mockResolvedValue({ disponible: true, vinculado: true })
    render(<AvisosTelegram />)
    fireEvent.click(await screen.findByRole('button', { name: 'Recibir avisos por Telegram' }))
    expect(await screen.findByRole('link', { name: 'Abrir Telegram' })).toHaveAttribute('href', URL_BOT)

    fireEvent.focus(window)
    expect(await screen.findByText('Activados')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Abrir Telegram' })).not.toBeInTheDocument()
  })

  it('ofrece mandar el mensaje a mano si Telegram no se abre', async () => {
    const writeText = vi.fn().mockResolvedValue()
    vi.stubGlobal('navigator', { ...navigator, clipboard: { writeText } })
    telegram.estado.mockResolvedValue({ disponible: true, vinculado: false })
    render(<AvisosTelegram />)
    fireEvent.click(await screen.findByRole('button', { name: 'Recibir avisos por Telegram' }))
    expect(await screen.findByText('/start abc')).toBeInTheDocument()
    expect(screen.getByText('@BoxlyBot')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Copiar mensaje' }))
    expect(await screen.findByRole('button', { name: 'Copiado' })).toBeInTheDocument()
    expect(writeText).toHaveBeenCalledWith('/start abc')
    vi.unstubAllGlobals()
  })

  it('se desactiva desde el portal', async () => {
    telegram.estado.mockResolvedValueOnce({ disponible: true, vinculado: true })
    telegram.estado.mockResolvedValue({ disponible: true, vinculado: false })
    render(<AvisosTelegram />)
    fireEvent.click(await screen.findByRole('button', { name: 'Desactivar' }))
    expect(await screen.findByRole('button', { name: 'Recibir avisos por Telegram' })).toBeInTheDocument()
    expect(telegram.desactivar).toHaveBeenCalledWith('tok')
  })

  it('muestra el error si no se puede crear el enlace', async () => {
    telegram.estado.mockResolvedValue({ disponible: true, vinculado: false })
    telegram.crearEnlace.mockRejectedValue(new Error('Tu taller no tiene los avisos por Telegram.'))
    render(<AvisosTelegram />)
    fireEvent.click(await screen.findByRole('button', { name: 'Recibir avisos por Telegram' }))
    expect(await screen.findByText('Tu taller no tiene los avisos por Telegram.')).toBeInTheDocument()
  })
})
