import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import process from 'node:process'
import { describe, expect, it } from 'vitest'

// La CSP del Caddyfile permite el script inline de index.html (aplica el tema
// antes del primer pintado) por su hash. Si alguien cambia ese script sin
// actualizar el Caddyfile, el navegador lo bloquea en producción: este test lo
// frena antes. vitest corre desde frontend/.
const RAIZ = process.cwd()
const html = readFileSync(join(RAIZ, 'index.html'), 'utf8')
const caddyfile = readFileSync(join(RAIZ, '..', 'Caddyfile'), 'utf8')
const csp = /Content-Security-Policy "([^"]+)"/.exec(caddyfile)?.[1] ?? ''

function hash(texto) {
  return `'sha256-${createHash('sha256').update(texto, 'utf8').digest('base64')}'`
}

const inline = [...html.matchAll(/<script(\s[^>]*)?>([\s\S]*?)<\/script>/g)]
  .filter(([, atributos = '']) => !/\bsrc=|type="application\/ld\+json"/.test(atributos))
  .map(([, , cuerpo]) => cuerpo)

describe('CSP del Caddyfile', () => {
  it('permite cada script inline de index.html por su hash', () => {
    expect(inline.length).toBeGreaterThan(0)
    for (const cuerpo of inline) {
      // El parser HTML normaliza CRLF a LF antes de calcular el hash: con un
      // checkout de Windows (CRLF) el hash válido sigue siendo el de LF.
      const esperado = hash(cuerpo.replace(/\r\n?/g, '\n'))
      expect(csp, `Falta ${esperado} en script-src del Caddyfile`).toContain(esperado)
    }
  })

  it('no habilita scripts inline ni eval en general', () => {
    expect(csp).not.toMatch(/'unsafe-inline'|'unsafe-eval'/)
    expect(csp).toContain("frame-ancestors 'none'")
  })
})
