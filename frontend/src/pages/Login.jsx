import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'
import { haySesionVencida, olvidarSesionVencida } from '@/lib/sesion'
import { inicioSegunRol } from '@/routes/navegacion'
import { validarLogin } from '@/utils/validation'
import CampoClave from '@/components/ui/CampoClave'
import Field from '@/components/ui/Field'
import Button from '@/components/ui/Button'
import Alert from '@/components/ui/Alert'
import Logo from '@/components/ui/Logo'
import LlaveContacto from '@/components/ilustraciones/LlaveContacto'
import TallerLogin from '@/components/ilustraciones/TallerLogin'

export default function Login() {
  const [datos, setDatos] = useState({ email: '', password: '' })
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [enviando, setEnviando] = useState(false)
  // Si la sesión anterior venció, se avisa una vez (ver lib/sesion.js).
  const [sesionVencida] = useState(haySesionVencida)

  useEffect(() => {
    olvidarSesionVencida()
  }, [])

  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  function cambiar(campo, valor) {
    setDatos((previo) => ({ ...previo, [campo]: valor }))
    if (errores[campo]) setErrores((previo) => ({ ...previo, [campo]: undefined }))
    if (errorApi) setErrorApi('')
  }

  async function enviar(evento) {
    evento.preventDefault()

    const encontrados = validarLogin(datos)
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    setEnviando(true)
    setErrorApi('')
    try {
      const usuario = await login({ email: datos.email.trim(), password: datos.password })
      navigate(location.state?.desde ?? inicioSegunRol(usuario?.rol), { replace: true })
    } catch (error) {
      setErrorApi(error.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_minmax(420px,44%)]">
      <section className="relative hidden flex-col justify-between bg-graphite-800 p-12 lg:flex">
        <Logo tamano="lg" />
        <div className="max-w-md">
          <h1 className="text-4xl font-bold leading-tight tracking-tight text-ink">
            Todo el taller, de la recepción a la entrega.
          </h1>
          <p className="mt-4 text-muted">
            Clientes, vehículos, órdenes de trabajo, repuestos y turnos en un solo lugar.
          </p>
          <TallerLogin className="mt-10 w-full max-w-sm" />
        </div>
        <dl className="grid grid-cols-3 gap-6 border-t border-graphite-600 pt-6 text-sm">
          <div>
            <dt className="font-semibold text-ink">Administración</dt>
            <dd className="mt-1 text-muted">Usuarios, reportes y configuración</dd>
          </div>
          <div>
            <dt className="font-semibold text-ink">Recepción</dt>
            <dd className="mt-1 text-muted">Clientes, turnos y órdenes nuevas</dd>
          </div>
          <div>
            <dt className="font-semibold text-ink">Mecánico</dt>
            <dd className="mt-1 text-muted">Órdenes asignadas y diagnóstico</dd>
          </div>
        </dl>
        <div className="hazard-bar absolute inset-y-0 right-0 w-1.5" aria-hidden="true" />
      </section>

      <section className="flex items-center justify-center bg-graphite-900 px-5 py-12">
        <div className="w-full max-w-sm animate-bay-in">
          <div className="lg:hidden">
            <Logo tamano="md" />
          </div>

          <h2 className="mt-8 text-2xl font-semibold tracking-tight lg:mt-0">Iniciar sesión</h2>
          <p className="mt-2 text-sm text-muted">
            Ingresá con el correo que te asignó el administrador del taller.
          </p>

          <form onSubmit={enviar} noValidate className="mt-8 space-y-5">
            {errorApi ? (
              <Alert>{errorApi}</Alert>
            ) : (
              sesionVencida && (
                <Alert tipo="warning">Tu sesión venció. Volvé a iniciar sesión para seguir.</Alert>
              )
            )}

            <Field
              label="Correo"
              name="email"
              type="email"
              autoComplete="username"
              placeholder="usuario@gmail.com"
              icono="correo"
              value={datos.email}
              onChange={(e) => cambiar('email', e.target.value)}
              error={errores.email}
              disabled={enviando}
            />

            <CampoClave
              label="Contraseña"
              name="password"
              autoComplete="current-password"
              placeholder="••••••••"
              icono="llave"
              value={datos.password}
              onChange={(e) => cambiar('password', e.target.value)}
              error={errores.password}
              disabled={enviando}
            />

            {/* La llave girada reemplaza al spinner mientras se envía. */}
            <Button type="submit" disabled={enviando} aria-busy={enviando || undefined} className="group w-full">
              <LlaveContacto girada={enviando} />
              {enviando ? 'Arrancando…' : 'Arrancar'}
            </Button>
          </form>

          <p className="mt-8 text-sm text-muted">
            ¿Olvidaste tu contraseña? Pedile al administrador que la restablezca.
          </p>
        </div>
      </section>
    </div>
  )
}
