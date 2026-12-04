import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import { DIAS_SEMANA } from '@/services/mecanicos'
import { ETIQUETAS_ESTADO } from '@/utils/etiquetas'
import { etiquetaDia } from '@/utils/fechas'

const TONOS_TURNO = {
  pendiente: 'neutro',
  confirmado: 'ambar',
  en_taller: 'ambar',
  completado: 'ok',
  asistio: 'ok',
  cancelado: 'peligro',
}

/* Calendario de la semana: navegación entre semanas y, por día, las franjas
   del mecánico y sus turnos con el cliente. */
export default function CalendarioSemana({ semana, hoy, franjasPorDia, turnosPorDia, clientesPorId }) {
  return (
    <>
      <div className="mt-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="font-semibold">Calendario</h2>
          <p className="text-sm text-muted">
            Semana del {etiquetaDia(semana.inicio)} al {etiquetaDia(semana.fin)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variante="secundario" onClick={semana.anterior}>
            ← Anterior
          </Button>
          <Button variante="fantasma" onClick={semana.actual}>
            Esta semana
          </Button>
          <Button variante="secundario" onClick={semana.siguiente}>
            Siguiente →
          </Button>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        {semana.dias.map((dia, indice) => {
          const franjas = franjasPorDia[indice]
          const turnos = turnosPorDia.get(dia) ?? []
          return (
            <section
              key={dia}
              className={`rounded-box border bg-graphite-800 p-3 ${
                dia === hoy ? 'border-amber/60' : 'border-graphite-700'
              } ${franjas.length === 0 ? 'opacity-70' : ''}`}
            >
              <header className="flex items-baseline justify-between gap-1">
                <h3 className="text-sm font-semibold">
                  {DIAS_SEMANA[indice].slice(0, 3)} <span className="text-muted">{etiquetaDia(dia)}</span>
                </h3>
                {dia === hoy && <Badge tono="ambar">Hoy</Badge>}
              </header>
              <p className="mt-1 font-mono text-xs text-muted">
                {franjas.length
                  ? franjas.map((f) => `${f.hora_desde}–${f.hora_hasta}`).join(' · ')
                  : 'Franco'}
              </p>
              <ul className="mt-3 space-y-2">
                {turnos.length === 0 && (
                  <li className="rounded-box border border-dashed border-graphite-600 px-2 py-3 text-center text-xs text-muted">
                    Sin turnos
                  </li>
                )}
                {turnos.map((turno) => {
                  const cliente = clientesPorId.get(turno.cliente_id)
                  return (
                    <li key={turno.id} className="rounded-box border border-graphite-600 bg-graphite-700 p-2">
                      <div className="flex flex-wrap items-center justify-between gap-1">
                        <span className="font-mono text-xs font-semibold text-amber-texto">{turno.hora}</span>
                        <Badge tono={TONOS_TURNO[turno.estado]}>
                          {ETIQUETAS_ESTADO[turno.estado] ?? turno.estado}
                        </Badge>
                      </div>
                      <p className="mt-1 text-xs font-medium">{turno.motivo}</p>
                      {cliente && (
                        <p className="text-xs text-muted">
                          {cliente.apellido}, {cliente.nombre}
                        </p>
                      )}
                    </li>
                  )
                })}
              </ul>
            </section>
          )
        })}
      </div>
    </>
  )
}
