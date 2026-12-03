import Field from '@/components/ui/Field'
import Icono from '@/components/ui/Icono'
import Textarea from '@/components/ui/Textarea'
import { MAX_MENSAJE_PORTAL, MAX_PIE_TICKET } from './formularioTaller'

// Secciones del formulario de datos del taller. Cada una recibe `campo`, que
// arma value/onChange/error/disabled del input (ver useConfigTaller).

// Misma tarjeta que usan las secciones de Configuración.
const CLASE_TARJETA = 'rounded-box border border-graphite-600 bg-graphite-800 p-5'

function SeccionTaller({ id, icono, titulo, descripcion, columnas, children }) {
  return (
    <section className={CLASE_TARJETA} aria-labelledby={id}>
      <h2 id={id} className="flex items-center gap-2 font-semibold">
        <Icono nombre={icono} className="h-5 w-5 text-amber-texto" />
        {titulo}
      </h2>
      <p className="mt-1 text-sm text-muted">{descripcion}</p>
      <div className={`mt-4 grid grid-cols-1 gap-4 ${columnas}`}>{children}</div>
    </section>
  )
}

function Contador({ largo, maximo }) {
  return (
    <p className={`mt-1 text-right text-xs ${largo > maximo ? 'text-danger' : 'text-muted'}`}>
      {largo}/{maximo}
    </p>
  )
}

export function SeccionIdentidad({ campo }) {
  return (
    <SeccionTaller
      id="taller-identidad"
      icono="clientes"
      titulo="Identidad"
      descripcion="Cómo se llama el taller y su razón social."
      columnas="sm:grid-cols-2"
    >
      <Field label="Nombre" {...campo('nombre')} maxLength={120} />
      <Field label="Razón social" {...campo('razon_social')} maxLength={120} />
      <Field label="CUIT" {...campo('cuit')} maxLength={13} ayuda="11 dígitos, con o sin guiones." />
    </SeccionTaller>
  )
}

export function SeccionContacto({ campo }) {
  return (
    <SeccionTaller
      id="taller-contacto"
      icono="correo"
      titulo="Contacto"
      descripcion="Dónde está el taller y cómo ubicarlo."
      columnas="sm:grid-cols-2"
    >
      <Field label="Dirección" className="sm:col-span-2" {...campo('direccion')} maxLength={200} />
      <Field label="Teléfono" {...campo('telefono')} maxLength={30} />
      <Field
        label="Email"
        type="email"
        {...campo('email')}
        maxLength={120}
        placeholder="contacto@taller.com"
      />
      <Field
        label="Sitio web"
        className="sm:col-span-2"
        {...campo('sitio_web')}
        maxLength={200}
        placeholder="https://"
      />
    </SeccionTaller>
  )
}

export function SeccionAtencion({ campo }) {
  return (
    <SeccionTaller
      id="taller-atencion"
      icono="horarios"
      titulo="Atención"
      descripcion="Horario de atención y garantía de los trabajos."
      columnas="sm:grid-cols-3"
    >
      <Field label="Horario de apertura" type="time" {...campo('hora_apertura')} />
      <Field label="Horario de cierre" type="time" {...campo('hora_cierre')} />
      <Field
        label="Días de garantía"
        type="number"
        min={0}
        max={3650}
        inputMode="numeric"
        {...campo('dias_garantia')}
        ayuda="Entre 0 y 3650."
      />
    </SeccionTaller>
  )
}

export function SeccionTextos({ campo }) {
  const mensaje = campo('mensaje_portal')
  const pie = campo('pie_ticket')
  return (
    <SeccionTaller
      id="taller-textos"
      icono="portal"
      titulo="Textos"
      descripcion="Mensajes que ve el cliente en el portal y al pie del ticket de cobro."
      columnas=""
    >
      <div>
        <Textarea
          label="Mensaje para el portal del cliente"
          rows={3}
          {...mensaje}
          ayuda="Aparece como aviso arriba del portal."
        />
        <Contador largo={mensaje.value.length} maximo={MAX_MENSAJE_PORTAL} />
      </div>
      <div>
        <Textarea
          label="Pie del ticket de cobro"
          rows={2}
          {...pie}
          ayuda="Se imprime al pie del ticket de cobro."
        />
        <Contador largo={pie.value.length} maximo={MAX_PIE_TICKET} />
      </div>
    </SeccionTaller>
  )
}
