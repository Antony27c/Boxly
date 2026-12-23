import { useId } from 'react'
import { pesos } from '@/utils/formato'
import Manometro from './Manometro'
import { maximoPersonas, necesidadesDe, precioMensual } from './oferta'

/** "¿Qué plan me conviene?": personas del taller y lo que necesita. Lo resuelve Planes. */
export default function ElegirPlan({ planes, personas, necesidades, sugerido, sinPrecio, onPersonas, onNecesidad, children }) {
  const id = useId()
  const maximo = maximoPersonas(planes)
  const ilimitado = planes.some((plan) => plan.max_personal == null)
  const texto = `${personas}${ilimitado && personas === maximo ? ' o más' : ''} ${personas === 1 ? 'persona' : 'personas'}`
  const precio = sugerido && !sinPrecio ? precioMensual(sugerido) : null

  return (
    <div className="elegir-plan" role="group" aria-label="Elegí tu plan">
      <div className="elegir-plan-controles">
        {children}
        <label htmlFor={`${id}-personas`}>
          ¿Cuántos trabajan en el taller? <span aria-hidden="true">{texto}</span>
        </label>
        <input
          id={`${id}-personas`}
          type="range"
          min="1"
          max={maximo}
          value={personas}
          aria-valuetext={texto}
          style={{ '--pasos': Math.max(1, maximo - 1), '--lleno': `${((personas - 1) / Math.max(1, maximo - 1)) * 100}%` }}
          onChange={(evento) => onPersonas(Number(evento.target.value))}
        />
        <fieldset>
          <legend>¿Qué necesitás?</legend>
          {necesidadesDe(planes).map(({ clave, texto: nombre }) => (
            <label key={clave}>
              <input type="checkbox" checked={necesidades.includes(clave)} onChange={() => onNecesidad(clave)} />
              {nombre}
            </label>
          ))}
        </fieldset>
        <p role="status" className="elegir-plan-resultado">
          {sugerido ? (
            <>Te conviene <strong>{sugerido.nombre}</strong>{precio != null && <>, {pesos(precio)} por mes</>}.</>
          ) : 'Ningún plan cubre todo eso. Escribinos y lo vemos.'}
        </p>
      </div>
      <Manometro valor={personas} maximo={maximo} cubre={sugerido ? Math.min(maximo, sugerido.max_personal ?? maximo) : 0} />
    </div>
  )
}
