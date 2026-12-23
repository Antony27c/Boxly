import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Loader from '@/components/ui/Loader'
import { formatearFechaHora } from '@/lib/fechas'
import { SeccionAtencion, SeccionContacto, SeccionIdentidad, SeccionTextos } from './SeccionesTaller'
import MarcaTaller from './MarcaTaller'
import useConfigTaller from './useConfigTaller'

/* Datos del taller (ticket y portal). El estado, la validación y el guardado
   viven en `useConfigTaller` y `formularioTaller`; las secciones del
   formulario, en `SeccionesTaller`. */
export default function ConfigTaller() {
  const { taller, cargando, error, recargar, form, errorApi, guardando, hayCambios, enviar, campo } =
    useConfigTaller()

  if (cargando && !taller) {
    return <Loader texto="Cargando datos del taller…" />
  }

  if (!taller) {
    return (
      <div className="space-y-4">
        <Alert>{error || 'No pudimos cargar los datos del taller.'}</Alert>
        <Button variante="secundario" onClick={recargar}>
          Reintentar
        </Button>
      </div>
    )
  }

  if (!form) {
    return <Loader texto="Cargando datos del taller…" />
  }

  return (
    <div className="animate-bay-in space-y-5">
      <div>
        <p className="text-sm text-muted">
          Estos datos se muestran en el ticket de cobro y en el portal del cliente.
        </p>
        {taller.actualizado_en && (
          <p className="mt-1 text-xs text-muted">
            Última actualización: {formatearFechaHora(taller.actualizado_en)}
          </p>
        )}
      </div>

      <form onSubmit={enviar} noValidate className="space-y-5">
        {errorApi && <Alert>{errorApi}</Alert>}

        <SeccionIdentidad campo={campo} />
        <SeccionContacto campo={campo} />
        <SeccionAtencion campo={campo} />
        <SeccionTextos campo={campo} />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted" aria-live="polite">
            {hayCambios ? 'Tienes cambios sin guardar.' : ''}
          </p>
          <Button type="submit" cargando={guardando} disabled={!hayCambios}>
            Guardar cambios
          </Button>
        </div>
      </form>

      {taller.marca_disponible && <MarcaTaller taller={taller} />}
    </div>
  )
}
