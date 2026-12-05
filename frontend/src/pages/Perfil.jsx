import { useState } from 'react'
import { Link } from 'react-router-dom'
import FormCambioClave from '@/components/cuenta/FormCambioClave'
import FormCambioEmail from '@/components/cuenta/FormCambioEmail'
import FormularioPlegable from '@/components/cuenta/FormularioPlegable'
import FormDatosPersonales from '@/components/cuenta/FormDatosPersonales'
import Badge from '@/components/ui/Badge'
import Button from '@/components/ui/Button'
import { clasesBoton } from '@/components/ui/ButtonClases'
import Confirmacion from '@/components/ui/Confirmacion'
import EncabezadoPagina from '@/components/ui/EncabezadoPagina'
import Icono from '@/components/ui/Icono'
import { useAuth } from '@/context/AuthContext'
import { useToast } from '@/context/ToastContext'
import { etiquetaRol } from '@/routes/navegacion'

const CLASE_TARJETA = 'rounded-box border border-graphite-600 bg-graphite-800 p-5'

function Seccion({ id, icono, titulo, descripcion, children }) {
  return (
    <section className={CLASE_TARJETA} aria-labelledby={id}>
      <h2 id={id} className="flex items-center gap-2 font-semibold">
        <Icono nombre={icono} className="h-5 w-5 text-amber-texto" />
        {titulo}
      </h2>
      {descripcion && <p className="mt-1 text-sm text-muted">{descripcion}</p>}
      <div className="mt-4 max-w-md">{children}</div>
    </section>
  )
}

/* Perfil propio de cualquier rol (superadmin, administrador, recepción, mecánico
   y cliente): datos personales, correo, contraseña y sesiones. La apariencia y la
   accesibilidad quedan en Configuración. */
export default function Perfil() {
  const { usuario, logout } = useAuth()
  const { avisar } = useToast()
  const [confirmandoSalida, setConfirmandoSalida] = useState(false)

  return (
    <div className="animate-bay-in space-y-5">
      <EncabezadoPagina
        titulo="Mi perfil"
        descripcion="Tus datos, tu correo y la seguridad de tu cuenta."
        acciones={
          <Link to="/configuracion" className={clasesBoton('secundario')}>
            <Icono nombre="ajustes" className="h-4 w-4" />
            Apariencia y accesibilidad
          </Link>
        }
      />

      <Seccion id="perfil-datos" icono="clientes" titulo="Datos personales">
        <dl className="mb-5 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
          <div>
            <dt className="sr-only">Rol</dt>
            <dd>
              <Badge tono="ambar">{etiquetaRol(usuario?.rol)}</Badge>
            </dd>
          </div>
        </dl>
        <FormDatosPersonales onListo={() => avisar('Datos guardados')} />
      </Seccion>

      <Seccion
        id="perfil-correo"
        icono="correo"
        titulo="Correo"
        descripcion="Con este correo entrás a Boxly. Para cambiarlo, confirmalo desde el correo nuevo."
      >
        <p className="mb-4 text-sm">
          <span className="text-muted">Correo actual: </span>
          <strong className="break-all font-medium text-ink">{usuario?.email ?? '—'}</strong>
        </p>
        <FormularioPlegable
          textoBoton="Cambiar correo"
          tituloAdvertencia="Cambiar el correo"
          advertencia="Te vamos a mandar un enlace al correo nuevo. Hasta que lo confirmes, el correo actual sigue valiendo. Al confirmarlo se cierran todas tus sesiones, y vas a tener que entrar de nuevo con el correo nuevo. Para empezar te pedimos tu contraseña actual."
        >
          {({ plegar }) => <FormCambioEmail onCancelar={plegar} />}
        </FormularioPlegable>
      </Seccion>

      <Seccion
        id="perfil-clave"
        icono="llave"
        titulo="Contraseña"
        descripcion="Elegí una contraseña nueva. Al cambiarla se cierran tus otras sesiones abiertas; esta sigue activa."
      >
        <FormularioPlegable
          textoBoton="Cambiar contraseña"
          tituloAdvertencia="Cambiar la contraseña"
          advertencia="Te vamos a pedir tu contraseña actual. Al guardar la nueva se cierran tus sesiones en los otros dispositivos; esta sigue activa. La contraseña nueva tiene que cumplir las reglas: de 8 a 72 caracteres, combinando letras y números."
        >
          {({ plegar }) => (
            <FormCambioClave
              onCancelar={plegar}
              onListo={() => {
                plegar()
                avisar('Contraseña cambiada. Cerramos tus otras sesiones.')
              }}
            />
          )}
        </FormularioPlegable>
      </Seccion>

      <Seccion
        id="perfil-sesiones"
        icono="salir"
        titulo="Sesiones"
        descripcion="Si usaste Boxly en una computadora o un celular que no son tuyos, cerrá todas tus sesiones. También se cierra la de este dispositivo: vas a tener que volver a entrar."
      >
        <Button variante="secundario" onClick={() => setConfirmandoSalida(true)} data-lectura>
          Cerrar sesión en todos los dispositivos
        </Button>
      </Seccion>

      <Confirmacion
        abierto={confirmandoSalida}
        titulo="Cerrar sesión en todos los dispositivos"
        mensaje="Se cierran todas tus sesiones abiertas, incluida la de este dispositivo. Para seguir, vas a tener que iniciar sesión de nuevo."
        textoConfirmar="Cerrar todas las sesiones"
        peligrosa={false}
        onConfirmar={logout}
        onCerrar={() => setConfirmandoSalida(false)}
      />
    </div>
  )
}
