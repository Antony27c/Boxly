// Métricas del administrador con datos ficticios. Decorativa: quien la usa la envuelve
// en aria-hidden.
const RESUMEN = [
  { nombre: 'Órdenes cerradas', valor: '38', antes: '31' },
  { nombre: 'Facturado', valor: '$ 4,2 M', antes: '$ 3,6 M' },
  { nombre: 'Tiempo promedio', valor: '2,1 días', antes: '2,6 días' },
]
const MECANICOS = [
  { nombre: 'Leo R.', ordenes: 21 },
  { nombre: 'Nico T.', ordenes: 17 },
]
const MAXIMO = Math.max(...MECANICOS.map((mecanico) => mecanico.ordenes))

export default function MaquetaMetricas() {
  return (
    <div className="pointer-events-none select-none rounded-box border border-graphite-700 bg-graphite-900 p-5 shadow-lift">
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-xl font-extrabold tracking-tight">Métricas</p>
        <p className="text-xs text-muted">Este mes</p>
      </div>

      <dl className="mt-3 divide-y divide-graphite-700">
        {RESUMEN.map((dato) => (
          <div key={dato.nombre} className="flex items-baseline justify-between gap-3 py-3">
            <dt className="text-sm">
              {dato.nombre}
              <span className="block text-xs text-muted">Período anterior: {dato.antes}</span>
            </dt>
            <dd className="shrink-0 text-2xl font-bold tabular-nums tracking-tight">{dato.valor}</dd>
          </div>
        ))}
      </dl>

      <p className="mt-3 border-t border-graphite-700 pt-4 text-sm font-semibold">Órdenes por mecánico</p>
      <ul className="mt-3 space-y-3 text-xs">
        {MECANICOS.map((mecanico) => (
          <li key={mecanico.nombre}>
            <p className="flex justify-between"><span>{mecanico.nombre}</span><span className="tabular-nums">{mecanico.ordenes}</span></p>
            <div className="mt-1.5 h-2 rounded-full bg-graphite-700">
              <div className="h-full rounded-full bg-amber" style={{ width: `${(mecanico.ordenes / MAXIMO) * 100}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
