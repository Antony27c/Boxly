import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import PantallaEjemplo from '@/components/landing/PantallaEjemplo'

function abrir(titulo = 'La orden') {
  const boton = screen.getByRole('button', { name: `Ampliar: ${titulo}` })
  boton.focus()
  fireEvent.click(boton)
  return { boton, dialogo: screen.getByRole('dialog', { name: titulo }) }
}

afterEach(() => vi.restoreAllMocks())

describe('Ampliación de las pantallas de ejemplo', () => {
  it.each([
    ['orden', 'La orden'],
    ['portal', 'El seguimiento del cliente'],
    ['hoy', 'El tablero de hoy'],
    ['mecanico', 'Mi trabajo'],
    ['metricas', 'Las métricas del taller'],
  ])('abre %s como diálogo con contenido legible y lo cierra', (id, titulo) => {
    render(<PantallaEjemplo id={id} />)
    const { boton, dialogo } = abrir(titulo)
    expect(dialogo).toHaveAttribute('aria-modal', 'true')
    expect(dialogo).toHaveAccessibleDescription()
    expect(within(dialogo).getByRole('region', { name: `Vista ampliada: ${titulo}` })).toHaveAttribute('tabindex', '0')
    expect(within(dialogo).getByText(/Los nombres, vehículos y montos son ficticios/)).toBeVisible()
    expect(dialogo).toHaveFocus()
    expect(document.body.style.overflow).toBe('hidden')
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cerrar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(boton).toHaveFocus()
    expect(document.body.style.overflow).not.toBe('hidden')
  })

  it('amplía con controles o teclado, respeta los límites y permite restablecer', () => {
    render(<PantallaEjemplo id="orden" />)
    const { dialogo } = abrir()
    const visor = within(dialogo).getByRole('region')
    const aumentar = within(dialogo).getByRole('button', { name: 'Aumentar zoom' })
    const reducir = within(dialogo).getByRole('button', { name: 'Reducir zoom' })
    const restablecer = within(dialogo).getByRole('button', { name: 'Restablecer zoom al 100%' })
    expect(restablecer).toHaveTextContent('100%')
    fireEvent.click(aumentar)
    expect(restablecer).toHaveTextContent('125%')
    expect(visor.firstChild.style.zoom).toBe('1.25')
    fireEvent.keyDown(visor, { key: '+' })
    expect(restablecer).toHaveTextContent('150%')
    fireEvent.keyDown(visor, { key: '+', ctrlKey: true })
    expect(restablecer).toHaveTextContent('150%')
    for (let i = 0; i < 5; i += 1) fireEvent.click(aumentar)
    expect(restablecer).toHaveTextContent('200%')
    expect(aumentar).toBeDisabled()
    for (let i = 0; i < 8; i += 1) fireEvent.keyDown(visor, { key: '-' })
    expect(restablecer).toHaveTextContent('75%')
    expect(reducir).toBeDisabled()
    fireEvent.keyDown(visor, { key: '0' })
    expect(restablecer).toHaveTextContent('100%')
    fireEvent.click(aumentar)
    fireEvent.click(restablecer)
    expect(restablecer).toHaveTextContent('100%')
  })

  it('cierra con Escape o con el fondo y devuelve el foco al disparador', () => {
    render(<PantallaEjemplo id="orden" />)
    const { boton } = abrir()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(boton).toHaveFocus()
    abrir()
    const fondo = screen.getAllByRole('button', { name: 'Cerrar' }).find((elemento) => !elemento.closest('[role="dialog"]'))
    fireEvent.click(fondo)
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(boton).toHaveFocus()
  })

  it('mantiene el recorrido del teclado dentro del diálogo', () => {
    // JSDOM no calcula layout; en navegador los controles tienen offsetParent.
    vi.spyOn(HTMLElement.prototype, 'offsetParent', 'get').mockReturnValue(document.body)
    render(<PantallaEjemplo id="orden" />)
    const { dialogo } = abrir()
    const cerrar = within(dialogo).getByRole('button', { name: 'Cerrar' })
    const visor = within(dialogo).getByRole('region')
    fireEvent.keyDown(document, { key: 'Tab', shiftKey: true })
    expect(visor).toHaveFocus()
    fireEvent.keyDown(document, { key: 'Tab' })
    expect(cerrar).toHaveFocus()
    fireEvent.keyDown(document, { key: 'Tab', shiftKey: true })
    expect(visor).toHaveFocus()
  })
})
