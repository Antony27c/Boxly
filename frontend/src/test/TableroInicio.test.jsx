import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import TableroInicio from '@/components/landing/TableroInicio'
import MaquetaHoy from '@/components/landing/maquetas/MaquetaHoy'

function montarDemo() {
  return render(<TableroInicio />, { wrapper: MemoryRouter })
}

describe('Mini demo del tablero de Inicio', () => {
  it('registra la entrega, actualiza la lista y su conteo y conserva el foco en el control', () => {
    montarDemo()
    const listos = screen.getByRole('group', { name: 'Listos para entregar' })
    expect(within(listos).getByText('Peugeot 208 · Marta S.')).toBeVisible()
    expect(within(listos).getByLabelText('Listos para entregar: 1')).toHaveTextContent('1')
    expect(screen.queryByRole('article', { name: 'Registro de entrega de ejemplo' })).not.toBeInTheDocument()

    const boton = screen.getByRole('button', { name: 'Registrar entrega de Peugeot 208 · Marta S.' })
    expect(boton.closest('[aria-hidden="true"]')).toBeNull()
    boton.focus()
    fireEvent.click(boton)

    expect(within(listos).queryByText('Peugeot 208 · Marta S.')).not.toBeInTheDocument()
    expect(within(listos).queryAllByRole('listitem')).toHaveLength(0)
    expect(within(listos).getByLabelText('Listos para entregar: 0')).toHaveTextContent('0')
    expect(within(listos).getByText('Sin autos pendientes de entrega.')).toBeVisible()
    expect(screen.getByRole('status')).toHaveTextContent('Entrega registrada: Peugeot 208 · Marta S., patente AD 789 GH. Autos listos para entregar: 0.')
    const recibo = screen.getByRole('article', { name: 'Registro de entrega de ejemplo' })
    expect(recibo).toBeVisible()
    expect(recibo).toHaveTextContent('Peugeot 208 · Marta S.')
    expect(recibo).toHaveTextContent('AD 789 GH')
    expect(recibo).toHaveTextContent('Entregado')
    expect(screen.getByLabelText('Turnos de hoy: 2')).toHaveTextContent('2')
    expect(screen.getByLabelText('Cobros por aprobar: 1')).toHaveTextContent('1')
    expect(screen.getByRole('button', { name: 'Deshacer entrega de Peugeot 208 · Marta S.' })).toBe(boton)
    expect(boton).toHaveFocus()
  })

  it('permite deshacer y repetir sin perder la fila original ni el foco', () => {
    montarDemo()
    const boton = screen.getByRole('button', { name: /Registrar entrega de Peugeot/ })
    boton.focus()
    fireEvent.click(boton)
    fireEvent.click(boton)

    const listos = screen.getByRole('group', { name: 'Listos para entregar' })
    expect(within(listos).getAllByRole('listitem')).toHaveLength(1)
    expect(within(listos).getByText('Peugeot 208 · Marta S.')).toBeVisible()
    expect(within(listos).getByLabelText('Listos para entregar: 1')).toHaveTextContent('1')
    expect(screen.getByRole('status')).toHaveTextContent('Entrega deshecha: Peugeot 208 · Marta S. vuelve a Listos para entregar. Autos listos para entregar: 1.')
    expect(screen.queryByRole('article', { name: 'Registro de entrega de ejemplo' })).not.toBeInTheDocument()
    expect(boton).toHaveFocus()

    fireEvent.click(boton)
    expect(within(listos).getByLabelText('Listos para entregar: 0')).toHaveTextContent('0')
    expect(screen.getByRole('article', { name: 'Registro de entrega de ejemplo' })).toBeVisible()
  })

  it('mantiene la maqueta decorativa de Producto sin botones ni cambios al usar la demo', () => {
    render(
      <>
        <div data-testid="maqueta-producto" aria-hidden="true"><MaquetaHoy /></div>
        <MemoryRouter><TableroInicio /></MemoryRouter>
      </>,
    )
    const producto = screen.getByTestId('maqueta-producto')
    expect(within(producto).queryAllByRole('button', { hidden: true })).toHaveLength(0)
    fireEvent.click(screen.getByRole('button', { name: /Registrar entrega de Peugeot/ }))
    expect(producto).toHaveTextContent('Peugeot 208 · Marta S.')
    expect(producto.querySelector('[data-bloque="listos"] li')).toHaveTextContent('AD 789 GH')
    expect(producto.querySelector('article')).toBeNull()
  })
})