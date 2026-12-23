import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import Hero from '@/components/landing/Hero'

const celular = () => document.querySelector('.taller-vivo-celular')
const boton = (nombre) => screen.getByRole('button', { name: nombre })
// Etapas y autos en el orden en que se leen.
const tablero = () => within(document.querySelector('.taller-vivo-lista')).getAllByRole('listitem')
  .map((fila) => fila.dataset.auto ?? fila.textContent)

describe('Demo del taller en la portada', () => {
  it('avanza un auto de etapa en etapa y le avisa a su dueño', () => {
    render(<Hero />)
    expect(tablero()).toEqual(['Ingresado2', 'cronos', 'gol', 'En diagnóstico1', 'peugeot', 'Listo1', 'hilux'])
    expect(celular()).toHaveTextContent('Recibimos tu auto')

    fireEvent.click(boton('Avanzar Fiat Cronos a En diagnóstico'))
    expect(tablero()).toEqual(['Ingresado1', 'gol', 'En diagnóstico2', 'cronos', 'peugeot', 'Listo1', 'hilux'])
    expect(celular()).toHaveTextContent('Lo estamos revisando')
    expect(screen.getByRole('status')).toHaveTextContent('Fiat Cronos pasó a En diagnóstico. Aviso a Juan')
    expect(boton('Avanzar Fiat Cronos a Listo')).toHaveFocus()

    fireEvent.click(boton('Avanzar Peugeot 208 a Listo'))
    expect(celular()).toHaveTextContent('Hola, Marta')
    expect(celular()).toHaveTextContent('Tu auto está listo')
    // Ya no tiene botón propio: el foco queda en un control que sí existe.
    expect(boton('Reiniciar')).toHaveFocus()
  })

  it('se puede reiniciar', () => {
    render(<Hero />)
    expect(boton('Reiniciar')).toBeDisabled()
    fireEvent.click(boton('Avanzar VW Gol a En diagnóstico'))
    fireEvent.click(boton('Reiniciar'))
    expect(tablero()).toEqual(['Ingresado2', 'cronos', 'gol', 'En diagnóstico1', 'peugeot', 'Listo1', 'hilux'])
    expect(boton('Avanzar Fiat Cronos a En diagnóstico')).toHaveFocus()
  })

  describe('primer avance automático', () => {
    let mostrar
    beforeEach(() => {
      vi.useFakeTimers()
      vi.stubGlobal('IntersectionObserver', class {
        constructor(aviso) { mostrar = (isIntersecting) => aviso([{ isIntersecting }]) }
        observe() {}
        disconnect() {}
      })
    })
    afterEach(() => {
      vi.useRealTimers()
      vi.unstubAllGlobals()
      document.documentElement.classList.remove('reducir-movimiento')
    })
    const esperar = () => act(() => vi.advanceTimersByTime(5000))

    it('el Cronos avanza solo una vez cuando se ve la demo, sin anunciarlo ni mover el foco', () => {
      render(<Hero />)
      esperar()
      expect(celular()).toHaveTextContent('Recibimos tu auto')
      mostrar(true)
      esperar()
      expect(celular()).toHaveTextContent('Lo estamos revisando')
      expect(screen.getByRole('status')).toBeEmptyDOMElement()
      expect(document.body).toHaveFocus()
    })

    it('no avanza si la persona ya tocó la demo ni con "Reducir movimiento"', () => {
      const vista = render(<Hero />)
      mostrar(true)
      fireEvent.pointerDown(screen.getByRole('region'))
      esperar()
      expect(celular()).toHaveTextContent('Recibimos tu auto')
      vista.unmount()

      document.documentElement.classList.add('reducir-movimiento')
      render(<Hero />)
      mostrar(true)
      esperar()
      expect(celular()).toHaveTextContent('Recibimos tu auto')
    })
  })
})
