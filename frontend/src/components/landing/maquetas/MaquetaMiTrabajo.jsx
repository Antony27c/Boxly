import Patente from '@/components/ui/Patente'

// "Mi trabajo" del mecánico (components/hoy/MiTrabajo.jsx) en el celular, con datos
// ficticios. Decorativa: quien la usa la envuelve en aria-hidden.
const ORDENES = [
  { auto: 'Fiat Cronos', patente: 'AB 123 CD', trabajo: 'Cambio de pastillas', etapa: 'En diagnóstico', accion: 'Marcar listo' },
  { auto: 'Peugeot 208', patente: 'AD 789 GH', trabajo: 'Embrague', etapa: 'Ingresado', accion: 'Empezar diagnóstico' },
  { auto: 'Ford Ka', patente: 'AE 654 LM', trabajo: 'Tren delantero', etapa: 'Esperando repuestos' },
]

export default function MaquetaMiTrabajo() {
  return (
    <div className="pointer-events-none mx-auto w-full max-w-[17rem] select-none rounded-[2rem] border-[6px] border-graphite-600 bg-graphite-900 p-3 shadow-lift">
      <div className="mx-auto mb-3 h-1.5 w-16 rounded-full bg-graphite-600" />
      <p className="text-xl font-extrabold tracking-tight">Mi trabajo</p>
      <p className="text-xs text-muted">Hola, Leo</p>

      <ul className="mt-3 space-y-2">
        {ORDENES.map((orden, indice) => (
          <li
            key={orden.patente}
            className={`rounded-box border bg-graphite-800 p-3 text-xs ${indice === 0 ? 'border-amber/70' : 'border-graphite-700'}`}
          >
            <div className="flex items-start justify-between gap-2">
              <p className="min-w-0 text-sm font-bold leading-tight">{orden.auto}</p>
              <Patente valor={orden.patente} tamano="sm" />
            </div>
            <p className="mt-1 text-muted">{orden.trabajo}</p>
            <p className="font-medium">{orden.etapa}</p>
            {orden.accion && (
              <p className={`mt-2 rounded-md py-2 text-center font-semibold ${indice === 0 ? 'bg-amber text-sobre-amber' : 'bg-graphite-700'}`}>
                {orden.accion}
              </p>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
