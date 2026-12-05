import { useState } from 'react'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import Field from '@/components/ui/Field'
import { useAuth } from '@/context/AuthContext'
import { authService } from '@/services/auth'

const MAXIMO = 80

// Misma política que el backend (PerfilUpdate): sin espacios de los costados, de 1 a 80.
function validarDatos({ nombre, apellido }) {
  const errores = {}
  for (const [campo, valor, texto] of [
    ['nombre', nombre.trim(), 'tu nombre'],
    ['apellido', apellido.trim(), 'tu apellido'],
  ]) {
    if (!valor) errores[campo] = `Ingresá ${texto}.`
    else if (valor.length > MAXIMO) errores[campo] = `Máximo ${MAXIMO} caracteres.`
  }
  return errores
}

/* Nombre y apellido propios (cualquier rol). El correo y el rol no se editan acá:
   el correo tiene su propio formulario con confirmación. */
export default function FormDatosPersonales({ onListo }) {
  const { token, usuario, actualizarUsuario } = useAuth()
  const [datos, setDatos] = useState({ nombre: usuario?.nombre ?? '', apellido: usuario?.apellido ?? '' })
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [enviando, setEnviando] = useState(false)

  const sinCambios =
    datos.nombre.trim() === (usuario?.nombre ?? '') && datos.apellido.trim() === (usuario?.apellido ?? '')

  function cambiar(campo, valor) {
    setDatos((previo) => ({ ...previo, [campo]: valor }))
    if (errores[campo]) setErrores((previo) => ({ ...previo, [campo]: undefined }))
    if (errorApi) setErrorApi('')
  }

  async function enviar(evento) {
    evento.preventDefault()
    const encontrados = validarDatos(datos)
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    setEnviando(true)
    setErrorApi('')
    try {
      const actualizado = await authService.actualizarPerfil(
        { nombre: datos.nombre.trim(), apellido: datos.apellido.trim() },
        token,
      )
      // Sin recargar: el nombre del menú y de la barra cambia al instante.
      actualizarUsuario(actualizado)
      setDatos({ nombre: actualizado.nombre, apellido: actualizado.apellido })
      onListo?.(actualizado)
    } catch (error) {
      setErrorApi(error.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={enviar} noValidate className="space-y-4" data-lectura>
      {errorApi && <Alert>{errorApi}</Alert>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field
          label="Nombre"
          autoComplete="given-name"
          value={datos.nombre}
          onChange={(e) => cambiar('nombre', e.target.value)}
          error={errores.nombre}
          disabled={enviando}
          maxLength={MAXIMO + 20}
        />
        <Field
          label="Apellido"
          autoComplete="family-name"
          value={datos.apellido}
          onChange={(e) => cambiar('apellido', e.target.value)}
          error={errores.apellido}
          disabled={enviando}
          maxLength={MAXIMO + 20}
        />
      </div>
      <Button type="submit" cargando={enviando} disabled={sinCambios}>
        {enviando ? 'Guardando…' : 'Guardar datos'}
      </Button>
    </form>
  )
}
