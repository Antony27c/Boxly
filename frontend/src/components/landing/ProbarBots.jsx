import Icono from '@/components/ui/Icono'

const BOTS = [
  { icono: 'whatsapp', nombre: 'WhatsApp', enlace: 'https://wa.me/5493875654168?text=Hola%2C%20tengo%20un%20taller%20y%20quiero%20conocer%20Boxly' },
  { icono: 'telegram', nombre: 'Telegram', enlace: 'https://t.me/BoxlyAvisosBot?start=demo' },
]

// Abren la demo de los avisos en el celular del visitante, sin registrarse.
export default function ProbarBots({ className = '' }) {
  return (
    <div role="group" aria-label="Probar los avisos de Boxly" className={`probar-bots ${className}`}>
      <p>Mirá en tu celular los avisos que recibirían tus clientes:</p>
      <div>
        {BOTS.map(({ icono, nombre, enlace }) => (
          <a key={nombre} href={enlace} target="_blank" rel="noopener noreferrer" className={`probar-bots-boton probar-bots-boton--${icono}`}>
            <Icono nombre={icono} className="h-5 w-5" />
            Probar en {nombre}
          </a>
        ))}
      </div>
    </div>
  )
}
