import { useId, useState } from 'react'
import Field from '@/components/ui/Field'
import Icono from '@/components/ui/Icono'

/**
 * Campo de contraseña con el "ojito" para mostrarla u ocultarla. Es un Field:
 * recibe las mismas props (label, error, ayuda, autoComplete, value, onChange…),
 * menos `type`.
 *
 * El input es siempre el mismo elemento (solo cambia su type), así que no pierde
 * el foco ni la posición del cursor. El botón no toma el foco con el mouse
 * (onMouseDown) pero sí con el teclado: Tab hasta él y Enter o Espacio.
 */
export default function CampoClave(props) {
  const [visible, setVisible] = useState(false)
  const idBoton = useId()

  return (
    <Field
      {...props}
      type={visible ? 'text' : 'password'}
      accion={
        <button
          id={idBoton}
          type="button"
          aria-label={visible ? 'Ocultar contraseña' : 'Mostrar contraseña'}
          aria-pressed={visible}
          disabled={props.disabled}
          onMouseDown={(evento) => evento.preventDefault()}
          onClick={() => setVisible((valor) => !valor)}
          className="flex h-9 w-9 items-center justify-center rounded-lg text-muted transition-colors hover:text-ink disabled:opacity-50"
        >
          <Icono nombre={visible ? 'ojo_tachado' : 'ojo'} className="h-4 w-4" />
        </button>
      }
    />
  )
}
