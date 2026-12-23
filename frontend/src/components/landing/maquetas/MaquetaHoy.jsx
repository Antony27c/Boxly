import Icono from '@/components/ui/Icono'
import Patente from '@/components/ui/Patente'

// Una sola fuente de datos ficticios para Producto y la mini demo de Inicio.
// Sin renderEntrega, esta maqueta sigue siendo estática y decorativa.
const BLOQUES = [
  {
    id: 'turnos',
    titulo: 'Turnos de hoy',
    icono: 'turnos',
    filas: [
      { hora: '09:00', texto: 'Service · Ana G.', patente: 'AC 456 EF' },
      { hora: '11:30', texto: 'Frenos · Juan P.', patente: 'AB 123 CD' },
    ],
  },
  {
    id: 'listos',
    titulo: 'Listos para entregar',
    icono: 'check',
    filas: [{ texto: 'Peugeot 208 · Marta S.', patente: 'AD 789 GH' }],
  },
  {
    id: 'cobros',
    titulo: 'Cobros por aprobar',
    icono: 'dinero',
    filas: [{ texto: 'OT-0039 · propuesto por Leo R.' }],
  },
  {
    id: 'stock',
    titulo: 'Stock bajo',
    icono: 'inventario',
    filas: [{ texto: 'Filtro de aceite · quedan 2' }],
  },
]

export default function MaquetaHoy({ enColumnas = false, entregaRegistrada = false, renderEntrega }) {
  const bloqueListos = BLOQUES.find((bloque) => bloque.id === 'listos')
  const entrega = bloqueListos.filas[0]
  // La simulación sólo descuenta el vehículo entregado, no vacía todo el bloque.
  const listos = entregaRegistrada
    ? bloqueListos.filas.filter((fila) => fila !== entrega)
    : bloqueListos.filas
  const interactiva = typeof renderEntrega === 'function'

  return (
    <div className={`${interactiva ? 'hoy-demo-tablero' : 'pointer-events-none select-none'} rounded-box border border-graphite-700 bg-graphite-900 p-4 shadow-lift`}>
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-xl font-extrabold tracking-tight">Hoy</p>
        <p className="text-xs text-muted">martes{interactiva ? ' · ejemplo' : ''}</p>
      </div>
      <div className={`mt-3 grid grid-cols-1 gap-3 ${enColumnas ? 'sm:grid-cols-2' : ''}`}>
        {BLOQUES.map((bloque) => {
          const filas = bloque.id === 'listos' ? listos : bloque.filas
          return (
            <div
              key={bloque.id}
              role={interactiva ? 'group' : undefined}
              aria-label={interactiva ? bloque.titulo : undefined}
              data-bloque={bloque.id}
              className="rounded-box border border-graphite-700 bg-graphite-800 p-3"
            >
              <p className="flex items-center justify-between gap-2 text-sm font-semibold">
                <span className="flex items-center gap-2">
                  <Icono nombre={bloque.icono} className="h-4 w-4 text-amber-texto" />
                  {bloque.titulo}
                </span>
                <span
                  className="rounded-full bg-graphite-700 px-2 font-mono text-xs"
                  aria-label={interactiva ? `${bloque.titulo}: ${filas.length}` : undefined}
                >
                  {filas.length}
                </span>
              </p>
              <ul className={`mt-2 space-y-1.5 text-xs ${interactiva && bloque.id === 'listos' ? 'hoy-demo-listos' : ''}`}>
                {filas.map((fila) => (
                  <li key={fila.texto} className="flex items-center justify-between gap-2">
                    <span className="min-w-0 truncate">
                      {fila.hora && <span className="mr-1.5 font-mono font-semibold">{fila.hora}</span>}
                      {fila.texto}
                    </span>
                    {fila.patente && <Patente valor={fila.patente} tamano="sm" />}
                  </li>
                ))}
              </ul>
              {interactiva && bloque.id === 'listos' && filas.length === 0 && (
                <p className="hoy-demo-vacio">Sin autos pendientes de entrega.</p>
              )}
            </div>
          )
        })}
      </div>
      {interactiva && renderEntrega(entrega, { pendientes: listos.length })}
    </div>
  )
}