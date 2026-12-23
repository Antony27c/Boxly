import '@/styles/manometro-planes.css'

const INICIO = -125
const RECORRIDO = 250

const angulo = (valor, maximo) => INICIO + (valor / maximo) * RECORRIDO
function punto(grados, radio) {
  const radianes = grados * Math.PI / 180
  return { x: 90 + Math.sin(radianes) * radio, y: 84 - Math.cos(radianes) * radio }
}

/**
 * Manómetro que mide personas en el taller. La zona dorada llega hasta donde cubre
 * el plan que conviene. Decorativo: el valor y el plan se leen en el selector de al lado.
 */
export default function Manometro({ valor, maximo, cubre }) {
  const a = punto(INICIO, 56)
  const b = punto(angulo(cubre, maximo), 56)
  const largo = angulo(cubre, maximo) - INICIO > 180 ? 1 : 0

  return (
    <div className="landing-manometro" aria-hidden="true">
      <svg viewBox="0 0 180 190" fill="none" focusable="false">
        <path className="landing-manometro-conector" d="M81 152h18v17H81zM77 169h26v10H77zM90 179v9" />
        <path className="landing-manometro-rosca" d="M79 158h22M79 163h22M79 174h22" />
        <circle className="landing-manometro-carcasa" cx="90" cy="84" r="72" />
        <circle className="landing-manometro-bisel" cx="90" cy="84" r="67" />
        <circle className="landing-manometro-esfera" cx="90" cy="84" r="62" />
        {cubre > 0 && <path className="landing-manometro-zona" d={`M${a.x} ${a.y}A56 56 0 ${largo} 1 ${b.x} ${b.y}`} />}
        <g className="landing-manometro-escala">
          {Array.from({ length: maximo + 1 }, (_, marca) => {
            const mayor = marca % 5 === 0
            const grados = angulo(marca, maximo)
            const exterior = punto(grados, 56)
            const interior = punto(grados, mayor ? 47 : 51)
            const numero = punto(grados, 38)
            return (
              <g key={marca}>
                <path d={`M${exterior.x} ${exterior.y}L${interior.x} ${interior.y}`} strokeWidth={mayor ? 1.5 : 0.8} />
                {mayor && <text x={numero.x} y={numero.y} dominantBaseline="middle" textAnchor="middle">{marca}</text>}
              </g>
            )
          })}
        </g>
        <text className="landing-manometro-valor" x="90" y="122" textAnchor="middle">{valor}</text>
        <text className="landing-manometro-leyenda" x="90" y="132" textAnchor="middle">{valor === 1 ? 'persona' : 'personas'}</text>
        <g className="landing-manometro-aguja" style={{ '--giro': `${angulo(valor, maximo)}deg` }}>
          <path d="m90 35 2.6 49L90 97l-2.6-13Z" />
          <circle cx="90" cy="84" r="6" />
        </g>
        <circle className="landing-manometro-eje" cx="90" cy="84" r="2.5" />
        <path className="landing-manometro-reflejo" d="M39 65a54 54 0 0 1 50-35" />
      </svg>
    </div>
  )
}
