// Colores de la marca del taller: a partir de uno solo se arma el juego de
// acentos del tema (index.css), ajustado para que los textos se lean.

const TINTA = [30, 33, 38]
const BLANCO = [255, 255, 255]
// Fondo menos favorable de cada tema (graphite-900 claro, graphite-700 oscuro).
const FONDO = { claro: [241, 242, 244], oscuro: [38, 42, 49] }

const TEXTO = 4.5
const FORMA = 3

export const VARIABLES = ['amber', 'amber-soft', 'amber-deep', 'amber-texto', 'sobre-amber'].map((v) => `--c-${v}`)

export function esColor(texto) {
  return /^#[0-9a-f]{6}$/i.test(texto ?? '')
}

function aRgb(hex) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))
}

function mezclar(color, otro, parte) {
  return color.map((c, i) => Math.round(c + (otro[i] - c) * parte))
}

function luminancia(rgb) {
  const [r, g, b] = rgb.map((c) => {
    const v = c / 255
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function contraste(a, b) {
  const [mayor, menor] = [luminancia(a), luminancia(b)].sort((x, y) => y - x)
  return (mayor + 0.05) / (menor + 0.05)
}

// Acerca el color al blanco o al negro hasta que cumpla.
function ajustar(color, extremo, cumple) {
  for (let parte = 0; parte < 1; parte += 0.04) {
    const probado = mezclar(color, extremo, parte)
    if (cumple(probado)) return probado
  }
  return extremo
}

export function paleta(hex, oscuro) {
  const fondo = oscuro ? FONDO.oscuro : FONDO.claro
  const extremo = oscuro ? BLANCO : [0, 0, 0]
  const sobreDe = (c) => (contraste(c, BLANCO) >= TEXTO ? BLANCO : TINTA)
  const acento = ajustar(
    aRgb(hex),
    extremo,
    (c) => contraste(c, fondo) >= FORMA && contraste(c, sobreDe(c)) >= TEXTO,
  )
  const sobre = sobreDe(acento)
  // Los textos de acento también van sobre el propio acento al 15%.
  const tenue = mezclar(fondo, acento, 0.15)
  const texto = ajustar(acento, extremo, (c) => contraste(c, tenue) >= TEXTO && contraste(c, fondo) >= TEXTO)
  // El tono de "hover" se aleja del texto que lleva encima.
  const suave = mezclar(acento, sobre === BLANCO ? [0, 0, 0] : BLANCO, 0.14)
  const valores = [acento, suave, texto, texto, sobre]
  return Object.fromEntries(VARIABLES.map((v, i) => [v, valores[i].join(' ')]))
}
