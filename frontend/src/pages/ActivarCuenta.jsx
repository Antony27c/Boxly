import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import Alert from '@/components/ui/Alert'
import Button from '@/components/ui/Button'
import CampoClave from '@/components/ui/CampoClave'
import Loader from '@/components/ui/Loader'
import Logo from '@/components/ui/Logo'
import { useAuth } from '@/context/AuthContext'
import { authService } from '@/services/auth'
import { inicioSegunRol } from '@/routes/navegacion'

function validarClave(password, repetida) {
  const errores = {}
  if (!password) errores.password = 'Elegí una contraseña.'
  else if (password.length < 8 || password.length > 72)
    errores.password = 'La contraseña debe tener entre 8 y 72 caracteres.'
  else if (/^\d+$/.test(password) || /^\p{L}+$/u.test(password))
    errores.password = 'La contraseña debe combinar letras y números.'
  if (repetida !== password) errores.repetida = 'Las contraseñas no coinciden.'
  return errores
}

/* El enlace nuevo trae el token en el fragmento (#token=…), que el navegador
   no manda al servidor y no queda en los logs; los enlaces ya enviados lo
   traen en la query (?token=…) y siguen andando. */
function tokenDelEnlace({ hash, search }) {
  return (
    new URLSearchParams(hash.replace(/^#/, '')).get('token') ??
    new URLSearchParams(search).get('token') ??
    ''
  )
}

/* A dónde seguir después de activar (#…&ir=/portal/orden/7): el correo de un presupuesto
   lleva directo a responderlo. Solo pantallas del portal. */
function destinoDelEnlace({ hash }) {
  const destino = new URLSearchParams(hash.replace(/^#/, '')).get('ir') ?? ''
  return /^\/portal\/orden\/\d+$/.test(destino) ? destino : null
}

export default function ActivarCuenta() {
  const location = useLocation()
  const [token] = useState(() => tokenDelEnlace(location))
  const [destino] = useState(() => destinoDelEnlace(location))
  const { login } = useAuth()
  const navigate = useNavigate()

  const [cliente, setCliente] = useState(null)
  const [cargando, setCargando] = useState(() => Boolean(token))
  const [errorEnlace, setErrorEnlace] = useState(() =>
    token ? '' : 'Falta el enlace de activación. Abrilo desde el correo que te mandó el taller.',
  )
  const [cuentaYaActiva, setCuentaYaActiva] = useState(false)

  const [password, setPassword] = useState('')
  const [repetida, setRepetida] = useState('')
  const [confirmo, setConfirmo] = useState(false)
  const [errores, setErrores] = useState({})
  const [errorApi, setErrorApi] = useState('')
  const [enviando, setEnviando] = useState(false)

  // El token sale de la barra de direcciones (y del historial) apenas se lee.
  useEffect(() => {
    if (location.hash || location.search) navigate(location.pathname, { replace: true })
  }, [location, navigate])

  useEffect(() => {
    if (!token) return
    let vigente = true
    authService
      .activacionInfo(token)
      .then((datos) => vigente && setCliente(datos))
      .catch((error) => {
        if (!vigente) return
        setCuentaYaActiva(error.status === 409)
        setErrorEnlace(error.message)
      })
      .finally(() => vigente && setCargando(false))
    return () => {
      vigente = false
    }
  }, [token])

  async function enviar(evento) {
    evento.preventDefault()
    const encontrados = validarClave(password, repetida)
    if (!confirmo) encontrados.confirmo = 'Confirmá que tus datos son correctos.'
    setErrores(encontrados)
    if (Object.keys(encontrados).length > 0) return

    setEnviando(true)
    setErrorApi('')
    try {
      await authService.activar({ token, password, confirmo_datos: true })
      const usuario = await login({ email: cliente.email, password })
      navigate(destino ?? inicioSegunRol(usuario?.rol), { replace: true })
    } catch (error) {
      setErrorApi(error.message)
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-graphite-900 px-5 py-12">
      <div className="w-full max-w-md animate-bay-in">
        <Logo tamano="md" />
        <h1 className="mt-8 text-2xl font-semibold tracking-tight">Activá tu cuenta</h1>

        {cargando ? (
          <Loader texto="Verificando tu enlace…" />
        ) : errorEnlace ? (
          <div className="mt-6 space-y-4">
            <Alert>{errorEnlace}</Alert>
            {cuentaYaActiva && (
              <Link
                to="/login"
                state={destino ? { desde: destino } : undefined}
                className="inline-block text-amber-texto hover:underline"
              >
                Ir a iniciar sesión
              </Link>
            )}
          </div>
        ) : (
          <form onSubmit={enviar} noValidate className="mt-6 space-y-5">
            <p className="text-sm text-muted">
              Estos son los datos que cargó el taller. Revisalos y elegí tu contraseña para entrar.
            </p>

            <dl className="space-y-2 rounded-box border border-graphite-700 bg-graphite-800 p-4 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-muted">Nombre</dt>
                <dd className="font-medium">
                  {cliente.nombre} {cliente.apellido}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted">DNI / CUIT</dt>
                <dd className="font-medium">{cliente.dni}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-muted">Correo (tu usuario)</dt>
                <dd className="break-all font-medium">{cliente.email}</dd>
              </div>
            </dl>

            {errorApi && <Alert>{errorApi}</Alert>}

            <CampoClave
              label="Contraseña"
              autoComplete="new-password"
              icono="llave"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              error={errores.password}
              disabled={enviando}
              ayuda="Mínimo 8 caracteres, combinando letras y números."
            />
            <CampoClave
              label="Repetí la contraseña"
              autoComplete="new-password"
              icono="llave"
              value={repetida}
              onChange={(e) => setRepetida(e.target.value)}
              error={errores.repetida}
              disabled={enviando}
            />

            <div>
              <label className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={confirmo}
                  onChange={(e) => setConfirmo(e.target.checked)}
                  disabled={enviando}
                />
                <span>Confirmo que mis datos son correctos.</span>
              </label>
              {errores.confirmo && (
                <p role="alert" className="mt-1.5 text-sm text-danger">
                  {errores.confirmo}
                </p>
              )}
            </div>

            <Button type="submit" cargando={enviando} className="w-full">
              {enviando ? 'Activando…' : 'Activar mi cuenta'}
            </Button>
            <p className="text-xs text-muted">
              Si algún dato está mal, no actives la cuenta y avisale al taller para que lo corrija.
            </p>
          </form>
        )}
      </div>
    </div>
  )
}
