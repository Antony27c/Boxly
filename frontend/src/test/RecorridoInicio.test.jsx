import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, within } from '@testing-library/react'
import RecorridoInicio from '@/components/landing/RecorridoInicio'

beforeEach(() => {
  const original = HTMLElement.prototype.getBoundingClientRect
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function () {
    if (this.classList.contains('recorrido-optica-foto')) {
      return { left: 20, top: 10, right: 500, bottom: 330, width: 480, height: 320, x: 20, y: 10, toJSON() {} }
    }
    return original.call(this)
  })
})
afterEach(() => vi.restoreAllMocks())

function selector() { return within(screen.getByRole('group', { name: 'Elegir la etapa de la ficha' })) }
function ficha() { return document.getElementById('recorrido-ficha') }
function inspeccionar() {
  fireEvent.click(selector().getByRole('button', { name: 'Mecánico' }))
  return screen.getByRole('group', { name: 'Foto de frenos con lupa de dos aumentos' })
}
function puntero(tipo, x, y, pointerType = 'mouse') {
  const evento = new MouseEvent(tipo, { bubbles: true, clientX: x, clientY: y })
  Object.defineProperty(evento, 'pointerType', { value: pointerType })
  return evento
}

describe('La misma orden a través del taller', () => {
  it('arranca como ingreso y mantiene las tres escenas completas a la vista', () => {
    render(<RecorridoInicio />)
    expect(ficha()).toHaveAttribute('data-etapa', 'recepcion')
    expect(screen.getByText('Ficha de ingreso')).toBeVisible()
    expect(screen.getAllByText('AB 123 CD')).toHaveLength(1)
    expect(screen.getByText('Ruido al frenar')).toBeVisible()
    const pasos = within(screen.getByRole('list', { name: 'Recorrido de la misma orden' })).getAllByRole('listitem')
    expect(pasos).toHaveLength(3)
    expect(pasos.map((paso) => within(paso).getByRole('heading').textContent)).toEqual([
      'Recepción abre la orden', 'El mecánico registra la reparación', 'El cliente sabe cuándo retirarlo',
    ])
    for (const paso of pasos) {
      expect(paso.querySelector('p')).toBeVisible()
      expect(within(paso).getByRole('heading').querySelector('button')).toBeInTheDocument()
    }
    expect(screen.getByRole('img', { name: /Un mecánico revisa el disco/ })).toBeVisible()
  })

  it('se puede elegir desde la ficha o desde los títulos sin ocultar las descripciones', () => {
    render(<RecorridoInicio />)
    fireEvent.click(screen.getByRole('button', { name: 'El mecánico registra la reparación' }))
    expect(ficha()).toHaveAttribute('data-etapa', 'mecanico')
    expect(selector().getByRole('button', { name: 'Mecánico' })).toHaveAttribute('aria-pressed', 'true')
    fireEvent.click(selector().getByRole('button', { name: 'Cliente' }))
    expect(screen.getByText('Tu Cronos está listo para retirar.')).toBeVisible()
    expect(screen.getByText('Aviso al cliente')).toBeVisible()
    expect(screen.getByRole('status')).toHaveTextContent('Aviso al cliente: Listo.')
    for (const paso of screen.getAllByRole('listitem')) expect(paso.querySelector('p')).toBeVisible()
  })

  it('apila las etapas según la dirección del recorrido y sólo expone la activa', () => {
    render(<RecorridoInicio />)
    const lugares = () => [...document.querySelectorAll('.recorrido-documento')]
      .map((pieza) => [pieza.dataset.lugar, pieza.getAttribute('aria-hidden')])
    expect(lugares()).toEqual([['activa', 'false'], ['despues', 'true'], ['despues', 'true']])
    fireEvent.click(selector().getByRole('button', { name: 'Mecánico' }))
    expect(lugares()).toEqual([['antes', 'true'], ['activa', 'false'], ['despues', 'true']])
  })

  it('recorre las etapas con flechas, Inicio y Fin conservando el foco en sus controles', () => {
    render(<RecorridoInicio />)
    const recepcion = selector().getByRole('button', { name: 'Recepción' })
    recepcion.focus()
    fireEvent.keyDown(recepcion, { key: 'ArrowRight' })
    const mecanico = selector().getByRole('button', { name: 'Mecánico' })
    expect(mecanico).toHaveFocus()
    expect(ficha()).toHaveAttribute('data-etapa', 'mecanico')
    fireEvent.keyDown(mecanico, { key: 'End' })
    const cliente = selector().getByRole('button', { name: 'Cliente' })
    expect(cliente).toHaveFocus()
    expect(ficha()).toHaveAttribute('data-etapa', 'cliente')
    fireEvent.keyDown(cliente, { key: 'Home' })
    expect(recepcion).toHaveFocus()
    const titulo = screen.getByRole('button', { name: 'Recepción abre la orden' })
    fireEvent.keyDown(titulo, { key: 'ArrowUp' })
    expect(screen.getByRole('button', { name: 'El cliente sabe cuándo retirarlo' })).toHaveFocus()
  })
})

describe('Recorrido que avanza con el scroll', () => {
  let cruzar
  function simularPantalla(fichaFija) {
    vi.stubGlobal('matchMedia', (consulta) => ({ matches: fichaFija && consulta.includes('min-height') }))
    vi.stubGlobal('IntersectionObserver', class {
      constructor(aviso) { cruzar = (paso) => act(() => aviso([{ target: paso, isIntersecting: true }])) }
      observe() {}
      disconnect() {}
    })
    Element.prototype.scrollIntoView = vi.fn()
  }
  afterEach(() => {
    vi.unstubAllGlobals()
    delete Element.prototype.scrollIntoView
  })

  it('con la ficha fija, bajar cambia la etapa y elegir un título lleva el scroll hasta ella', () => {
    simularPantalla(true)
    render(<RecorridoInicio />)
    const pasos = screen.getAllByRole('listitem')
    cruzar(pasos[1])
    expect(ficha()).toHaveAttribute('data-etapa', 'mecanico')

    fireEvent.click(screen.getByRole('button', { name: 'El cliente sabe cuándo retirarlo' }))
    expect(Element.prototype.scrollIntoView.mock.contexts[0]).toBe(pasos[2])
    cruzar(pasos[2])
    expect(ficha()).toHaveAttribute('data-etapa', 'cliente')
  })

  it('en celular el scroll no cambia la etapa y tocar no mueve la página', () => {
    simularPantalla(false)
    render(<RecorridoInicio />)
    cruzar(screen.getAllByRole('listitem')[2])
    expect(ficha()).toHaveAttribute('data-etapa', 'recepcion')
    fireEvent.click(selector().getByRole('button', { name: 'Cliente' }))
    expect(ficha()).toHaveAttribute('data-etapa', 'cliente')
    expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
  })
})

describe('Lupa real de la foto de frenos', () => {
  it('amplifica la misma imagen a 2x y cambia la zona visible al apuntar con mouse o toque', () => {
    render(<RecorridoInicio />)
    const foto = inspeccionar()
    const original = within(foto).getByRole('img')
    const detalle = foto.querySelector('.recorrido-lupa img')
    expect(detalle.getAttribute('src')).toBe(original.getAttribute('src'))
    expect(detalle.closest('[aria-hidden="true"]')).toBeInTheDocument()
    expect(foto.style.getPropertyValue('--detalle-ancho')).toBe('960px')
    expect(foto.style.getPropertyValue('--detalle-alto')).toBe('640px')
    // Punto (75%,50%): el centro del detalle corresponde a ese punto de la foto.
    fireEvent(foto, puntero('pointermove', 380, 170))
    expect(foto.style.getPropertyValue('--detalle-izquierda')).toBe('-640px')
    expect(foto.style.getPropertyValue('--detalle-arriba')).toBe('-240px')
    // Un gesto de scroll con el dedo no mueve continuamente la lente.
    fireEvent(foto, puntero('pointermove', 80, 80, 'touch'))
    expect(foto.style.getPropertyValue('--detalle-izquierda')).toBe('-640px')
    // Un toque sí permite apuntar, sin preventDefault ni captura de puntero.
    const toque = puntero('pointerdown', 260, 170, 'touch')
    fireEvent(foto, toque)
    expect(foto.style.getPropertyValue('--detalle-izquierda')).toBe('-400px')
    expect(toque.defaultPrevented).toBe(false)
  })

  it('permite apuntar con flechas y volver al disco sin intervenir los atajos del navegador', () => {
    render(<RecorridoInicio />)
    const foto = inspeccionar()
    foto.focus()
    const comienzo = foto.style.getPropertyValue('--detalle-izquierda')
    fireEvent.keyDown(foto, { key: 'ArrowRight' })
    expect(foto.style.getPropertyValue('--detalle-izquierda')).not.toBe(comienzo)
    expect(foto).toHaveFocus()
    fireEvent.keyDown(foto, { key: 'Home' })
    expect(foto.style.getPropertyValue('--detalle-izquierda')).toBe(comienzo)
    fireEvent.keyDown(foto, { key: 'ArrowRight', ctrlKey: true })
    expect(foto.style.getPropertyValue('--detalle-izquierda')).toBe(comienzo)
    expect(foto).toHaveAccessibleDescription(/flechas/)
  })
})
