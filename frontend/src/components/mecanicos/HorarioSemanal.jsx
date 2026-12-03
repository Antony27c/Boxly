import Button from '@/components/ui/Button'
import { DIAS_SEMANA } from '@/services/mecanicos'

function minutos(hora) {
  const [h, m] = hora.split(':').map(Number)
  return h * 60 + m
}

function horasTotales(horarios) {
  const total = horarios.reduce((suma, h) => suma + minutos(h.hora_hasta) - minutos(h.hora_desde), 0)
  return Math.round((total / 60) * 10) / 10
}

/* Franjas de trabajo del mecánico por día de la semana. El administrador
   agrega, edita (tocando la franja) y elimina; el resto solo las ve. */
export default function HorarioSemanal({ nombreMecanico, horarios, franjasPorDia, esAdmin, edicion, eliminacion }) {
  return (
    <section className="mt-6 rounded-box border border-graphite-700 bg-graphite-800 p-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-semibold">Horario semanal · {nombreMecanico}</h2>
          <p className="mt-0.5 text-sm text-muted">
            {horarios.length
              ? `${horasTotales(horarios)} h por semana en ${horarios.length} franja${horarios.length === 1 ? '' : 's'}`
              : 'Sin franjas cargadas no se pueden dar turnos: marcá qué días y a qué hora trabaja.'}
          </p>
        </div>
        {esAdmin && <Button onClick={() => edicion.editar({})}>Agregar franja</Button>}
      </header>

      <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-4 lg:grid-cols-7">
        {DIAS_SEMANA.map((dia, indice) => (
          <div key={dia} className="rounded-box border border-graphite-700 bg-graphite-900 p-3">
            <h3 className="text-sm font-semibold">{dia}</h3>
            <ul className="mt-2 space-y-1.5">
              {franjasPorDia[indice].length === 0 && <li className="text-xs text-muted">No trabaja</li>}
              {franjasPorDia[indice].map((franja) => (
                <li
                  key={franja.id}
                  className="flex items-center justify-between gap-1 rounded-box border border-amber/40 bg-amber/10 px-2 py-2 font-mono text-xs text-amber-deep sm:py-1"
                >
                  {esAdmin ? (
                    <button
                      type="button"
                      title="Editar franja"
                      className="hover:underline"
                      onClick={() => edicion.editar(franja)}
                    >
                      {franja.hora_desde}–{franja.hora_hasta}
                    </button>
                  ) : (
                    <span>
                      {franja.hora_desde}–{franja.hora_hasta}
                    </span>
                  )}
                  {esAdmin && (
                    <button
                      type="button"
                      aria-label="Eliminar franja"
                      className="min-h-8 min-w-8 px-1 text-muted hover:text-danger sm:min-h-0 sm:min-w-0"
                      onClick={() => eliminacion.pedir(franja)}
                    >
                      ×
                    </button>
                  )}
                </li>
              ))}
            </ul>
            {esAdmin && (
              <button
                type="button"
                onClick={() => edicion.editar({ dia_semana: indice })}
                className="mt-2 min-h-10 w-full rounded-lg border border-dashed border-graphite-600 px-2 py-1 text-xs sm:min-h-0 text-muted transition-colors hover:border-amber hover:text-amber-texto"
              >
                + Franja
              </button>
            )}
          </div>
        ))}
      </div>
    </section>
  )
}
