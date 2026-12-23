import Icono from '@/components/ui/Icono'
import { pesos } from '@/utils/formato'
import { precioAnual, precioMensual, subtituloPlan, textoPorDia } from './oferta'

// El botón de cada plan lleva a "#contacto?plan=<codigo>". El navegador no encuentra
// un elemento con ese id, así que el desplazamiento hasta #contacto lo hacemos acá.
// El formulario lee el plan del hash y escucha "hashchange".
function hashContacto(codigo) {
  return `#contacto?plan=${encodeURIComponent(codigo)}`
}

function irAContacto(evento, codigo) {
  if (evento.defaultPrevented || evento.button !== 0 || evento.metaKey || evento.ctrlKey || evento.shiftKey || evento.altKey) return
  evento.preventDefault()
  // Asignar el hash dispara "hashchange", que es lo que escucha el formulario.
  window.location.hash = hashContacto(codigo)
  const destino = document.getElementById('contacto')
  if (!destino) return
  const reducir =
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  destino.scrollIntoView?.({ behavior: reducir ? 'auto' : 'smooth', block: 'start' })
}

function Item({ texto }) {
  return (
    <li className="flex items-start gap-2 text-ink">
      <Icono nombre="check" className="mt-0.5 h-4 w-4 shrink-0 text-amber-texto" />
      <span className="min-w-0">{texto}</span>
    </li>
  )
}

function Precio({ plan, cargando, sinPrecio, anual }) {
  if (cargando) return <p className="text-sm text-muted">Cargando precio…</p>
  const mensual = sinPrecio ? null : precioMensual(plan)
  if (mensual == null) {
    return <p className="text-2xl font-bold tracking-tight text-ink">Consultanos</p>
  }
  const delAnio = anual ? precioAnual(plan) : null
  if (delAnio) {
    return (
      <>
        <p className="text-ink">
          <span className="text-3xl font-bold tracking-tight">{delAnio.total}</span>
          <span className="text-sm text-muted"> por año (pago anual)</span>
        </p>
        <p className="mt-1 text-sm font-semibold text-ink">
          Ahorrás {delAnio.ahorro} ({delAnio.pct}% de descuento)
        </p>
      </>
    )
  }
  return (
    <>
      <p className="text-ink">
        <span className="text-3xl font-bold tracking-tight">{pesos(mensual)}</span>
        <span className="text-sm text-muted"> por mes</span>
      </p>
      {anual ? (
        <p className="mt-1 text-sm text-muted">Este plan se paga mes a mes.</p>
      ) : (
        <p className="mt-1 text-sm text-muted">{textoPorDia(mensual)}</p>
      )}
    </>
  )
}

export default function TarjetaPlan({ plan, items, base = null, destacado, etiqueta = 'Recomendado', cargando, sinPrecio, anual, resumen = false }) {
  const subtitulo = subtituloPlan(plan)
  const Titulo = resumen ? 'h3' : 'h2'
  return (
    <li
      className={`landing-tarjeta landing-plan ${resumen ? 'landing-plan--resumen' : ''} ${
        destacado ? 'landing-plan--destacado' : ''
      }`}
    >
      {destacado && <p className="landing-plan-etiqueta">{etiqueta}</p>}
      <Titulo className="landing-plan-nombre">{plan.nombre}</Titulo>
      {subtitulo && <p className="landing-plan-subtitulo">{subtitulo}</p>}

      <div className="mt-4 min-h-[4.5rem]">
        <Precio plan={plan} cargando={cargando} sinPrecio={sinPrecio} anual={anual} />
      </div>

      <a
        href={resumen ? hashContacto(plan.codigo) : `/boxly${hashContacto(plan.codigo)}`}
        onClick={resumen ? (evento) => irAContacto(evento, plan.codigo) : undefined}
        className={`landing-boton mt-4 min-h-[44px] ${destacado ? '' : 'landing-boton--secundario'}`}
      >
        Quiero el plan {plan.nombre}
      </a>

      <div className="landing-plan-incluye">
        {base && <p>Todo lo de {base}, y además:</p>}
        <ul>
          {items.map((item) => <Item key={item.clave} texto={item.texto} />)}
        </ul>
      </div>
    </li>
  )
}
