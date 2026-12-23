import { useState } from 'react'
import Icono from '@/components/ui/Icono'

// Enmascarado como en backend/app/core/enmascarado.py: DNI, teléfono y correo dejan ver
// los últimos 4 caracteres; el nombre no se enmascara. Datos ficticios.
const DATOS = [
  { nombre: 'Cliente', valor: 'Juan Pérez', soporte: 'Juan Pérez' },
  { nombre: 'DNI', valor: '20111222', soporte: '****1222' },
  { nombre: 'Teléfono', valor: '11 5555 0142', soporte: '****0142' },
  { nombre: 'Correo', valor: 'juan@ejemplo.com', soporte: '****.com' },
]

function Ficha({ campo, oculta = false }) {
  return (
    <dl>
      {DATOS.map((dato) => (
        <div key={dato.nombre}>
          <dt>{dato.nombre}</dt>
          <dd data-oculto={oculta}>{oculta ? <span className="sr-only">Sin acceso</span> : dato[campo]}</dd>
        </div>
      ))}
    </dl>
  )
}

/** Demo de Seguridad: qué ve el taller y qué ve Boxly, con y sin acceso de soporte. */
export default function AccesoSoporteDemo() {
  const [acceso, setAcceso] = useState(false)

  return (
    <div className="soporte-demo" role="group" aria-label="Demostración: acceso de soporte">
      <div className="soporte-ficha">
        <p className="soporte-titulo">Lo que ves vos</p>
        <Ficha campo="valor" />
        <button
          type="button"
          className={`landing-boton ${acceso ? 'landing-boton--secundario' : ''}`}
          onClick={() => setAcceso((previo) => !previo)}
        >
          {acceso ? 'Revocar el acceso' : 'Dar acceso por 4 horas'}
        </button>
      </div>

      <div className="soporte-ficha soporte-ficha--boxly" data-acceso={acceso}>
        <p className="soporte-titulo">
          <Icono nombre={acceso ? 'ojo' : 'ojo_tachado'} className="h-4 w-4" />
          Lo que ve Boxly
        </p>
        <Ficha key={String(acceso)} campo="soporte" oculta={!acceso} />
        <p role="status" className="soporte-estado">
          {acceso ? 'Solo lectura, durante 4 horas.' : 'Sin tu permiso, nada.'}
        </p>
      </div>
      <p className="soporte-nota">Ejemplo con datos ficticios.</p>
    </div>
  )
}
