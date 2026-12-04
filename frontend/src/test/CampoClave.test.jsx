import { fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import CampoClave from '@/components/ui/CampoClave'

function Ejemplo(props) {
  const [valor, setValor] = useState('')
  return (
    <CampoClave
      label="Contraseña"
      autoComplete="current-password"
      value={valor}
      onChange={(e) => setValor(e.target.value)}
      {...props}
    />
  )
}

describe('CampoClave (el ojito)', () => {
  it('arranca oculta y alterna el tipo del input y el aria del botón', () => {
    render(<Ejemplo />)
    const input = screen.getByLabelText('Contraseña')
    const boton = screen.getByRole('button', { name: 'Mostrar contraseña' })
    expect(input).toHaveAttribute('type', 'password')
    expect(boton).toHaveAttribute('aria-pressed', 'false')

    fireEvent.click(boton)
    expect(input).toHaveAttribute('type', 'text')
    expect(screen.getByRole('button', { name: 'Ocultar contraseña' })).toHaveAttribute('aria-pressed', 'true')

    fireEvent.click(screen.getByRole('button', { name: 'Ocultar contraseña' }))
    expect(input).toHaveAttribute('type', 'password')
    expect(screen.getByRole('button', { name: 'Mostrar contraseña' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('el botón no envía el formulario (type="button")', () => {
    let enviado = false
    render(
      <form onSubmit={(e) => { e.preventDefault(); enviado = true }}>
        <Ejemplo />
      </form>,
    )
    const boton = screen.getByRole('button', { name: 'Mostrar contraseña' })
    expect(boton).toHaveAttribute('type', 'button')
    fireEvent.click(boton)
    expect(enviado).toBe(false)
  })

  it('no pierde el foco, el valor ni el cursor al alternar', () => {
    render(<Ejemplo />)
    const input = screen.getByLabelText('Contraseña')
    fireEvent.change(input, { target: { value: 'Secreta123' } })
    input.focus()
    input.setSelectionRange(3, 3)

    const boton = screen.getByRole('button', { name: 'Mostrar contraseña' })
    // Con el mouse el botón no roba el foco: se cancela el mousedown.
    expect(fireEvent.mouseDown(boton)).toBe(false)
    fireEvent.click(boton)

    expect(screen.getByLabelText('Contraseña')).toBe(input)
    expect(input).toHaveFocus()
    expect(input).toHaveValue('Secreta123')
    expect(input.selectionStart).toBe(3)
  })

  it('anda con el teclado: el botón es un <button> que entra en el orden de Tab', () => {
    render(<Ejemplo />)
    const boton = screen.getByRole('button', { name: 'Mostrar contraseña' })
    expect(boton.tagName).toBe('BUTTON')
    expect(boton).not.toHaveAttribute('tabindex', '-1')
    boton.focus()
    expect(boton).toHaveFocus()
    // Enter y Espacio sobre un <button> disparan click: es lo que hace el navegador.
    fireEvent.click(boton)
    expect(screen.getByLabelText('Contraseña')).toHaveAttribute('type', 'text')
  })

  it('respeta el autoComplete y el resto de las props', () => {
    render(<Ejemplo autoComplete="new-password" name="clave" />)
    const input = screen.getByLabelText('Contraseña')
    expect(input).toHaveAttribute('autocomplete', 'new-password')
    expect(input).toHaveAttribute('name', 'clave')
  })

  it('con el campo deshabilitado el ojito también', () => {
    render(<Ejemplo disabled />)
    expect(screen.getByRole('button', { name: 'Mostrar contraseña' })).toBeDisabled()
  })
})
