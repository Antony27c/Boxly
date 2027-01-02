import { useState } from 'react'
import Button from '@/components/ui/Button'
import { pesos } from '@/utils/formato'
import TrabajosPresupuesto from './TrabajosPresupuesto'

const OPCIONES = [
  { acepta: true, marcado: 'border-ok bg-ok/10 text-ok' },
  { acepta: false, marcado: 'border-danger bg-danger/10 text-danger' },
]

/* Elegir qué se acepta: trabajo por trabajo si el presupuesto lo permite, o todo junto.
   Lo usan el cliente en su portal y el mostrador cuando la respuesta llega por teléfono.
   `textos`: { si, no } con las palabras de quien decide. */
export default function DecidirPresupuesto({ presupuesto, textos, enviando, onResponder, children }) {
  const [elegido, setElegido] = useState({})
  const { items, por_partes: porPartes } = presupuesto
  const unoPorUno = porPartes && items.length > 1
  const faltan = items.filter((item) => elegido[item.id] === undefined).length
  const aceptado = items.reduce((suma, item) => suma + (elegido[item.id] ? Number(item.subtotal) : 0), 0)

  function responder(acepta) {
    onResponder(items.map((item) => ({ item_id: item.id, acepta: acepta ?? elegido[item.id] })))
  }

  return (
    <div className="space-y-4">
      <TrabajosPresupuesto
        presupuesto={presupuesto}
        pie={
          unoPorUno &&
          ((item) => (
            <fieldset className="mt-3 grid grid-cols-2 gap-2" disabled={enviando}>
              <legend className="sr-only">{item.descripcion}</legend>
              {OPCIONES.map(({ acepta, marcado }) => (
                <label
                  key={String(acepta)}
                  className={`flex min-h-11 cursor-pointer items-center justify-center rounded-box border px-3 text-sm font-medium transition-colors focus-within:outline focus-within:outline-2 focus-within:outline-amber ${
                    elegido[item.id] === acepta ? marcado : 'border-graphite-600 hover:border-graphite-500'
                  }`}
                >
                  <input
                    type="radio"
                    className="sr-only"
                    name={`item-${item.id}`}
                    checked={elegido[item.id] === acepta}
                    onChange={() => setElegido((previo) => ({ ...previo, [item.id]: acepta }))}
                  />
                  {acepta ? textos.si : textos.no}
                </label>
              ))}
            </fieldset>
          ))
        }
      />

      <p className="flex items-baseline justify-between border-t border-graphite-700 pt-3">
        <span className="text-sm text-muted">{unoPorUno && faltan < items.length ? 'Total de lo aceptado' : 'Total'}</span>
        <span className="text-xl font-semibold">
          {pesos(unoPorUno && faltan < items.length ? aceptado : presupuesto.total)}
        </span>
      </p>

      {children}

      <div className="flex flex-col gap-2 sm:flex-row sm:justify-end">
        {unoPorUno ? (
          <>
            {faltan === items.length && (
              <Button variante="secundario" disabled={enviando} onClick={() => responder(true)}>
                {textos.si} todo
              </Button>
            )}
            <Button cargando={enviando} disabled={faltan > 0} onClick={() => responder()}>
              {faltan > 0 ? `Falta decidir ${faltan} de ${items.length}` : textos.enviar}
            </Button>
          </>
        ) : (
          <>
            <Button variante="secundario" disabled={enviando} onClick={() => responder(false)}>
              {textos.no}
            </Button>
            <Button cargando={enviando} onClick={() => responder(true)}>
              {textos.si}
            </Button>
          </>
        )}
      </div>
    </div>
  )
}
