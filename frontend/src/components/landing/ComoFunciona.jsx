import frenos from '@/assets/taller/revision-frenos.jpg'
import PantallaEjemplo from '@/components/landing/PantallaEjemplo'
import '@/styles/producto.css'

// Del turno a la entrega: el recorrido real de una orden en Boxly
// (docs/Guia-de-uso.md, secciones 3, 4 y 6).
const PASOS_RECORRIDO = [
  {
    titulo: 'Turno',
    texto: 'Recepción agenda día, horario y servicio. Cada horario admite un solo auto.',
  },
  {
    titulo: 'Recepción y orden',
    texto: 'Llega el auto: con "Recibir auto" o con la patente se abre la orden, con su cliente y su mecánico.',
  },
  {
    titulo: 'Diagnóstico y trabajo',
    texto: 'El mecánico avanza las etapas, carga trabajos y repuestos y suma fotos. Sin tocar precios.',
  },
  {
    titulo: 'Cotización y aviso',
    texto: 'Recepción cotiza las líneas pendientes. El cliente sigue cada etapa en su portal y recibe avisos por correo.',
  },
  {
    titulo: 'Cobro',
    texto: 'Con la orden lista se emite el cobro. El cliente paga en el taller y registrás el pago con su medio: efectivo, tarjeta, transferencia u otro.',
  },
  {
    titulo: 'Entrega',
    texto: 'Con el pago registrado entregás el auto: la orden pasa a Entregado y queda en el historial de órdenes del vehículo.',
  },
]

// Foto de frenos de Gustavo Fring, Pexels 6870299. Se sirve con la app.
export default function ComoFunciona() {
  return (
    <section
      id="como-funciona"
      aria-labelledby="como-funciona-titulo"
      className="landing-seccion scroll-mt-20"
    >
      <div className="landing-caja pasos-taller">
        <div className="pasos-escena">
          <img src={frenos} alt="" loading="lazy" decoding="async" width="1280" height="853" />
          <PantallaEjemplo id="orden" />
        </div>

        <div>
          <h2 id="como-funciona-titulo" className="landing-titulo">
            Del turno a la entrega
          </h2>
          <p className="landing-bajada">
            El auto recorre el taller y la orden lo acompaña. Todos ven en qué etapa está, también el cliente.
          </p>

          <ol className="pasos-lista">
            {PASOS_RECORRIDO.map((paso, indice) => (
              <li key={paso.titulo}>
                <span aria-hidden="true" className="pasos-numero">{indice + 1}</span>
                <h3>
                  <span className="sr-only">Paso {indice + 1}: </span>
                  {paso.titulo}
                </h3>
                <p>{paso.texto}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  )
}
