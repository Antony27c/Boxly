import { useRef, useState } from 'react'
import Icono from '@/components/ui/Icono'
import HerramientasRol from '@/components/landing/HerramientasRol'
import PantallaEjemplo from '@/components/landing/PantallaEjemplo'
import '@/styles/producto.css'

// Funciones por rol (docs/Landing.md, tarea L2). Todo sale de lo que Boxly hace
// hoy: el menú de cada rol (routes/navegacion.js) y docs/Guia-de-uso.md.
// No sumar nada que el sistema no tenga.
const ROLES_LANDING = [
  {
    id: 'recepcion',
    pantalla: 'hoy',
    nombre: 'Recepción',
    resumen: 'El mostrador: turnos, clientes, órdenes y cobros en una sola pantalla.',
    funciones: [
      {
        titulo: 'Turnos sin superposiciones',
        texto: 'Agenda de lunes a sábado con un auto por horario y el WhatsApp para confirmar o recordar el turno, ya armado. Cuando el cliente llega, "Recibir auto" abre la orden.',
      },
      {
        titulo: 'Alta de cliente y vehículo',
        texto: 'Un asistente de tres pasos. Si el DNI o el teléfono ya existen, Boxly te avisa para no cargarlo dos veces.',
      },
      {
        titulo: 'Recibir un auto con la patente',
        texto: 'Escribís la patente y Boxly busca el resto. Contás el trabajo, elegís mecánico y entrega estimada.',
      },
      {
        titulo: 'Cotizar y cobrar',
        texto: 'Le ponés precio a las líneas "a cotizar", emitís el cobro y, cuando el cliente paga en el local, registrás el pago con su medio: efectivo, tarjeta, transferencia u otro.',
      },
      {
        titulo: 'Repuestos con stock',
        texto: 'Inventario de repuestos con su precio y su stock. Cuando un repuesto llega al mínimo, aparece un aviso en la pantalla de hoy.',
      },
    ],
  },
  {
    id: 'mecanico',
    pantalla: 'mecanico',
    nombre: 'Mecánico',
    resumen: 'Su trabajo del día, ordenado, sin precios ni planillas.',
    funciones: [
      {
        titulo: 'Mi trabajo',
        texto: 'Solo sus órdenes abiertas, ordenadas por lo que hay que hacer primero y con el botón de la acción que le toca.',
      },
      {
        titulo: 'Etapas con comentario',
        texto: 'Ingresado, en diagnóstico, esperando repuestos, listo. Cada paso deja un comentario que el cliente ve en su seguimiento.',
      },
      {
        titulo: 'Fotos de cada etapa',
        texto: 'Sube fotos desde el celular al cambiar de etapa o desde la pestaña Fotos de la orden.',
      },
      {
        titulo: 'Trabajos y repuestos sin precio',
        texto: 'Carga lo que hizo y lo que usó del inventario. El repuesto toma su precio solo y la mano de obra queda "a cotizar".',
      },
      {
        titulo: 'Su horario',
        texto: 'Ve las franjas que le cargó el administrador.',
      },
    ],
  },
  {
    id: 'administrador',
    pantalla: 'metricas',
    nombre: 'Administrador',
    resumen: 'Todo lo de recepción, más el control del negocio y de los datos.',
    funciones: [
      {
        titulo: 'Métricas del taller',
        texto: 'Órdenes cerradas, facturado, tiempo promedio de trabajo y órdenes por mecánico, comparando períodos.',
      },
      {
        titulo: 'Personal y horarios',
        texto: 'Alta y baja de usuarios del taller y las franjas horarias de cada mecánico.',
      },
      {
        titulo: 'Tu suscripción',
        texto: 'Ves tu plan, hasta cuándo está pago y el historial de pagos, y activás o cancelás el débito automático con Mercado Pago.',
      },
    ],
    // Respaldo, auditoría y soporte se cuentan una sola vez, en la sección Seguridad.
    enlace: { href: '#seguridad', texto: 'Respaldo, auditoría y acceso de soporte bajo tu control' },
  },
  {
    id: 'cliente',
    pantalla: 'portal',
    nombre: 'Cliente',
    resumen: 'Tus clientes siguen su auto desde el celular, sin llamar al taller.',
    funciones: [
      {
        titulo: 'Portal propio',
        texto: 'Entra con su correo y ve sus órdenes: la etapa actual, la entrega estimada y el total.',
      },
      {
        titulo: 'Seguimiento del trabajo',
        texto: 'El recorrido completo de la orden, con la descripción y las fotos que subió el taller en cada etapa.',
      },
      {
        titulo: 'Avisos por correo',
        texto: 'Le llega un correo cuando su orden cambia de etapa y cuando el taller emite el cobro.',
      },
      {
        titulo: 'Pago online',
        texto: 'Paga el cobro con Mercado Pago desde el portal, en los talleres con el cobro online habilitado. Todavía no está disponible para todos: consultanos.',
      },
    ],
  },
]

// Pestañas accesibles (patrón tablist de WAI-ARIA): foco itinerante, flechas,
// Inicio y Fin. Todos los paneles están en el HTML; los inactivos van `hidden`.
export default function Funciones() {
  const [activo, setActivo] = useState(0)
  const pestanas = useRef([])

  function elegir(indice) {
    const total = ROLES_LANDING.length
    const siguiente = (indice + total) % total
    setActivo(siguiente)
    pestanas.current[siguiente]?.focus()
  }

  function alTeclear(evento) {
    const acciones = {
      ArrowRight: () => elegir(activo + 1),
      ArrowDown: () => elegir(activo + 1),
      ArrowLeft: () => elegir(activo - 1),
      ArrowUp: () => elegir(activo - 1),
      Home: () => elegir(0),
      End: () => elegir(ROLES_LANDING.length - 1),
    }
    const accion = acciones[evento.key]
    if (!accion) return
    evento.preventDefault()
    accion()
  }

  return (
    <section id="funciones" aria-labelledby="funciones-titulo" className="landing-seccion producto-inicio scroll-mt-20">
      <div className="landing-caja">
        <div className="caja-herramientas">
          <span className="caja-manija" aria-hidden="true" />
          <div className="caja-tapa">
            <div>
              <h1 id="funciones-titulo" className="producto-titulo">
                Cómo funciona Boxly en tu taller
              </h1>
              <p className="landing-bajada">
                Recepción, mecánicos, administración y clientes comparten Boxly. Cada persona abre su
                propia pantalla, con lo que necesita para su parte del trabajo.
              </p>
            </div>
            <HerramientasRol activo={activo} />
          </div>
          <div className="caja-cierre" aria-hidden="true"><span /><span /></div>

          <div id="producto" className="caja-cajones scroll-mt-24">
            <h2 className="sr-only">Funciones por rol</h2>
            <div
              role="tablist"
              aria-label="Funciones por rol"
              aria-orientation="horizontal"
              className="producto-roles"
              style={{ '--i': activo, '--columna': activo % 2, '--fila': Math.floor(activo / 2) }}
            >
              {ROLES_LANDING.map((rol, indice) => {
                const seleccionada = indice === activo
                return (
                  <button
                    key={rol.id}
                    ref={(nodo) => {
                      pestanas.current[indice] = nodo
                    }}
                    type="button"
                    role="tab"
                    id={`funciones-pestana-${rol.id}`}
                    aria-selected={seleccionada}
                    aria-controls={`funciones-panel-${rol.id}`}
                    tabIndex={seleccionada ? 0 : -1}
                    onClick={() => setActivo(indice)}
                    onKeyDown={alTeclear}
                  >
                    {rol.nombre}
                  </button>
                )
              })}
            </div>

            {ROLES_LANDING.map((rol, indice) => (
              <div
                key={rol.id}
                role="tabpanel"
                id={`funciones-panel-${rol.id}`}
                aria-labelledby={`funciones-pestana-${rol.id}`}
                hidden={indice !== activo}
                tabIndex={0}
                className="producto-panel"
              >
                <div className="producto-lista">
                  <p className="producto-resumen">{rol.resumen}</p>
                  <ul>
                    {rol.funciones.map((funcion) => (
                      <li key={funcion.titulo}>
                        <h3>{funcion.titulo}</h3>
                        <p>{funcion.texto}</p>
                      </li>
                    ))}
                  </ul>
                  {rol.enlace && (
                    <a href={rol.enlace.href} className="producto-enlace">
                      {rol.enlace.texto}
                      <Icono nombre="flecha" className="h-4 w-4" />
                    </a>
                  )}
                </div>
                <PantallaEjemplo id={rol.pantalla} className="producto-pantalla" />
              </div>
            ))}
          </div>
        </div>

        <nav aria-label="Explorá el producto" className="producto-atajos">
          <span>También en esta página:</span>
          {[
            { href: '#como-funciona', texto: 'Del turno a la entrega' },
            { href: '#seguridad', texto: 'Seguridad' },
            { href: '#preguntas', texto: 'Preguntas frecuentes' },
          ].map(({ href, texto }) => <a key={href} href={href}>{texto}</a>)}
        </nav>
      </div>
    </section>
  )
}
