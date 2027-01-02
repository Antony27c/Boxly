import Icono from '@/components/ui/Icono'

const BOTS = [
  { icono: 'whatsapp', nombre: 'WhatsApp', enlace: 'https://wa.me/5493875654168?text=Hola%2C%20tengo%20un%20taller%20y%20quiero%20conocer%20Boxly' },
  { icono: 'telegram', nombre: 'Telegram', enlace: 'https://t.me/BoxlyAvisosBot?start=demo' },
]

// Abren el bot que cuenta qué es Boxly. Probarlo de verdad es «Pedí una demo».
export default function ConocerPorChat({ className = '' }) {
  return (
    <div role="group" aria-label="Conocer Boxly por chat" className={`conocer-chat ${className}`}>
      <p>Conocé Boxly desde tu celular: ejemplos de avisos, planes y dudas.</p>
      <div>
        {BOTS.map(({ icono, nombre, enlace }) => (
          <a key={nombre} href={enlace} target="_blank" rel="noopener noreferrer" className={`conocer-chat-boton conocer-chat-boton--${icono}`}>
            <Icono nombre={icono} className="h-5 w-5" />
            Ver en {nombre}
          </a>
        ))}
      </div>
    </div>
  )
}
