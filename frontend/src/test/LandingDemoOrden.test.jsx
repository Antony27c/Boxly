import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Hero from '@/components/landing/Hero'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('Demo de la orden en la landing', () => {
  it('sincroniza las tres etapas con el parte, el elevador y el portal', () => {
    render(<Hero />)
    const estacion = screen.getByRole('region', { name: 'Demostración de una orden de trabajo' })
    const demo = within(estacion)
    const portal = demo.getByRole('status')
    function comprobar(id, titulo, parte, aviso) {
      expect(estacion).toHaveAttribute('data-etapa', id)
      expect(demo.getByRole('listitem', { current: 'step' })).toHaveTextContent(titulo)
      expect(demo.getByRole('button', { name: titulo, pressed: true })).toBeInTheDocument()
      expect(demo.getByText(parte)).toBeInTheDocument()
      expect(portal).toHaveTextContent(aviso)
    }
    comprobar('diagnostico', 'En diagnóstico', /revisa los frenos/, 'Tu auto está en diagnóstico')
    fireEvent.click(demo.getByRole('button', { name: 'Ingresado' }))
    comprobar('ingresado', 'Ingresado', /ruido al frenar/, 'Recibimos tu auto')
    fireEvent.click(demo.getByRole('button', { name: 'Marcar como listo' }))
    comprobar('listo', 'Listo', /Pastillas cambiadas/, 'Tu auto está listo')
    fireEvent.click(demo.getByRole('button', { name: 'Reiniciar ejemplo' }))
    comprobar('diagnostico', 'En diagnóstico', /revisa los frenos/, 'Tu auto está en diagnóstico')
  })

  it('conserva la posición al pausar, salir de vista o invertir la maniobra', () => {
    let observar
    vi.stubGlobal('IntersectionObserver', class {
      constructor(callback) { observar = callback }
      observe() {}
      disconnect() {}
    })
    const pausaMotor = vi.fn()
    const movimiento = { pause: pausaMotor, play: vi.fn(), cancel: vi.fn(), currentTime: 0 }
    const animate = vi.fn(() => movimiento)
    const prototipo = Object.getPrototypeOf(document.createElementNS('http://www.w3.org/2000/svg', 'g'))
    const original = Object.getOwnPropertyDescriptor(prototipo, 'animate')
    Object.defineProperty(prototipo, 'animate', { configurable: true, value: animate })
    try {
      const vista = render(<Hero pausada={false} />)
      act(() => observar([{ isIntersecting: true, intersectionRatio: 1 }]))
      expect(movimiento.playbackRate).toBe(1)
      movimiento.currentTime = 700

      vista.rerender(<Hero pausada />)
      expect(pausaMotor).toHaveBeenCalled()
      expect(movimiento.currentTime).toBe(700)
      fireEvent.click(screen.getByRole('button', { name: 'Listo', exact: true }))
      expect(movimiento.currentTime).toBe(700)
      vista.rerender(<Hero pausada={false} />)
      expect(movimiento.playbackRate).toBe(-1)

      pausaMotor.mockClear()
      act(() => observar([{ isIntersecting: false, intersectionRatio: 0 }]))
      expect(pausaMotor).toHaveBeenCalled()
      expect(movimiento.currentTime).toBe(700)
      movimiento.play.mockClear()
      fireEvent.click(screen.getByRole('button', { name: 'En diagnóstico' }))
      expect(movimiento.play).not.toHaveBeenCalled()
      act(() => observar([{ isIntersecting: true, intersectionRatio: 1 }]))
      expect(movimiento.playbackRate).toBe(1)
      expect(movimiento.play).toHaveBeenCalled()
      expect(animate).toHaveBeenCalledTimes(1)
      vista.unmount()
      expect(movimiento.cancel).toHaveBeenCalled()
    } finally {
      if (original) Object.defineProperty(prototipo, 'animate', original)
      else delete prototipo.animate
    }
  })
})
