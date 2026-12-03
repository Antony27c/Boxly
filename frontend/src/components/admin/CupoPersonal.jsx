import { Link } from 'react-router-dom'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'

/* Link a los planes que acompaña cada aviso del tope de personal. */
export function LinkPlanes() {
  return (
    <Link to="/suscripcion" className="font-semibold underline">
      Ver planes
    </Link>
  )
}

/* "Nuevo usuario": con el plan lleno el alta de personal queda bloqueada hasta
   pasar de plan; las cuentas de cliente no cuentan para el tope y esta
   pantalla no las crea. */
export function AccionAltaUsuario({ limiteAlcanzado, onNuevo }) {
  return limiteAlcanzado ? (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <Button disabled>Nuevo usuario</Button>
      <span className="text-sm text-amber-texto">
        Llegaste al límite de tu plan · <LinkPlanes />
      </span>
    </div>
  ) : (
    <Button onClick={onNuevo}>Nuevo usuario</Button>
  )
}

function textoCupo(tope) {
  if (tope.maximo == null) return `Personal: ${tope.activo} · plan sin límite`
  return `Personal: ${tope.activo} de ${tope.maximo}${tope.plan ? ` en tu plan ${tope.plan}` : ''}`
}

/* Personal activo contra el tope del plan y, si sobra gente (por ejemplo
   después de bajar de plan), el aviso de qué hacer. */
export default function CupoPersonal({ tope, limiteAlcanzado, sobran }) {
  if (!tope) return null
  return (
    <>
      <p className="mt-3 text-sm">
        <span
          className={
            sobran > 0
              ? 'font-semibold text-danger'
              : limiteAlcanzado
                ? 'font-semibold text-amber-texto'
                : 'text-muted'
          }
        >
          {textoCupo(tope)}
        </span>
      </p>

      {sobran > 0 && (
        <div className="mt-4">
          <Alert tipo="warning">
            Tenés {tope.activo} personas activas en el personal y tu plan
            {tope.plan ? ` ${tope.plan}` : ''} permite hasta {tope.maximo}. Desactivá a quien ya
            no trabaje en el taller o pasá a un plan más grande; mientras tanto no podés sumar
            personal. <LinkPlanes />
          </Alert>
        </div>
      )}
    </>
  )
}
