import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { PLANES_RESPALDO } from '@/lib/funcionesPlan'
import { obtenerPlanesPublicos } from '@/services/publico'
import TarjetaPlan from './planes/TarjetaPlan'
import ElegirPlan from './planes/ElegirPlan'
import TablaPlanes from './planes/TablaPlanes'
import { hayPagoAnual, itemsDetalle, itemsResumen, planParaTaller } from './planes/oferta'
import '@/styles/planes-publicos.css'

// Sección "planes" de la landing (docs/Landing.md y docs/Oferta.md). Nombres, precios,
// cupos y descuento anual salen de GET /api/v1/publico/planes (los edita el
// superadmin). Inicio muestra el resumen; la página Planes suma el selector con el
// manómetro y la tabla comparativa. Si la API no responde se muestran los planes de
// respaldo sin precio y con "Consultanos".

const TITULO = 'Un plan para cada etapa de tu taller'
const PERSONAS_INICIAL = 4

function SelectorPeriodo({ anual, onCambiar }) {
  const opciones = [
    { valor: false, texto: 'Mensual' },
    { valor: true, texto: 'Anual' },
  ]
  return (
    <div
      role="group"
      aria-label="Período de pago"
      className="mt-8 inline-flex rounded-full border border-graphite-600 bg-graphite-800 p-1"
    >
      {opciones.map((opcion) => (
        <button
          key={opcion.texto}
          type="button"
          aria-pressed={anual === opcion.valor}
          onClick={() => onCambiar(opcion.valor)}
          className={`min-h-[40px] rounded-full px-5 text-sm font-semibold transition ${
            anual === opcion.valor ? 'bg-amber text-sobre-amber' : 'text-muted hover:text-ink'
          }`}
        >
          {opcion.texto}
        </button>
      ))}
    </div>
  )
}

export default function Planes({ resumen = false }) {
  const [planes, setPlanes] = useState(null)
  const [fallo, setFallo] = useState(false)
  const [anual, setAnual] = useState(false)
  const [personas, setPersonas] = useState(PERSONAS_INICIAL)
  const [necesidades, setNecesidades] = useState([])
  const [eligio, setEligio] = useState(false)

  useEffect(() => {
    let vigente = true
    obtenerPlanesPublicos()
      .then((datos) => {
        if (!vigente) return
        if (Array.isArray(datos) && datos.length > 0) setPlanes(datos)
        else setFallo(true)
      })
      .catch(() => {
        if (vigente) setFallo(true)
      })
    return () => {
      vigente = false
    }
  }, [])

  const cargando = planes === null && !fallo
  const lista = planes ?? PLANES_RESPALDO
  // El plan del medio va destacado (con 3 planes, el segundo) hasta que la persona usa el
  // selector: ahí se destaca el que le conviene.
  const recomendado = lista[Math.floor((lista.length - 1) / 2)]
  const sugerido = planParaTaller(lista, personas, necesidades)
  const destacado = eligio ? sugerido : recomendado
  const conAnual = !fallo && hayPagoAnual(lista)

  function cambiarPersonas(valor) {
    setEligio(true)
    setPersonas(valor)
  }

  function alternarNecesidad(clave) {
    setEligio(true)
    setNecesidades((previas) => (
      previas.includes(clave) ? previas.filter((item) => item !== clave) : [...previas, clave]
    ))
  }

  return (
    <section
      id="planes"
      aria-labelledby="planes-titulo"
      className={`landing-seccion scroll-mt-20 ${resumen ? 'landing-planes--resumen' : 'landing-planes--detalle'}`}
    >
      <div className="landing-caja">
        {resumen ? (
          <>
            <h2 id="planes-titulo" className="landing-titulo max-w-2xl">{TITULO}</h2>
            <p className="landing-bajada">
              Compará las opciones según el tamaño de tu equipo y las herramientas que necesitás.
            </p>
          </>
        ) : (
          <ElegirPlan
            planes={lista}
            personas={personas}
            necesidades={necesidades}
            sugerido={sugerido}
            sinPrecio={fallo || cargando}
            onPersonas={cambiarPersonas}
            onNecesidad={alternarNecesidad}
          >
            <h1 id="planes-titulo" className="planes-titulo">{TITULO}</h1>
          </ElegirPlan>
        )}

        {conAnual && <SelectorPeriodo anual={anual} onCambiar={setAnual} />}

        <ul
          className="mt-10 grid gap-6 md:grid-cols-3 md:items-stretch"
          aria-busy={cargando}
        >
          {lista.map((plan, i) => (
            <TarjetaPlan
              key={plan.codigo}
              plan={plan}
              resumen={resumen}
              {...(resumen ? { items: itemsResumen(lista, i) } : itemsDetalle(lista, i))}
              destacado={plan === destacado}
              etiqueta={eligio ? 'Para tu taller' : 'Recomendado'}
              sinPrecio={fallo}
              cargando={cargando}
              anual={conAnual && anual}
            />
          ))}
        </ul>

        {!resumen && <TablaPlanes planes={lista} elegido={destacado?.codigo} />}
        {resumen && (
          <Link to="/boxly/planes" className="landing-boton landing-boton--secundario mt-8">
            Ver todos los detalles de los planes
          </Link>
        )}
        <div className="mt-8 space-y-1 text-xs leading-relaxed text-muted">
          <p className="font-medium text-ink">Precios de referencia, sujetos a cambios.</p>
          <p>
            Precios finales en pesos argentinos. El pago es{' '}
            {conAnual ? 'mensual, o anual en los planes que lo ofrecen,' : 'mensual,'} con
            débito automático de Mercado Pago. Podés cambiar de plan cuando quieras desde la app.
            {!fallo && ' El valor por día divide el abono mensual por 30 y redondea a la centena.'}
          </p>
        </div>
      </div>
    </section>
  )
}
